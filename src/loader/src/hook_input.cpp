// Mouse-wheel notches, the middle-button drag and mouse-look from Input_Poll — see
// hook_input.h for the why.

#include <windows.h>

#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <mutex>

#include "hook_input.h"
#include "hook_keybinds.h"   // keybinds_on_poll
#include "hook_hud.h"        // hud_on_main_poll
#include "hook_util.h"
#include "loader.h"
#include "mem_safe.h"
#include "script_lua.h"    // script_try_emit_event_json, script_has_handler
#include "symbols.gen.h"   // GENERATED — Sym::

namespace rsmm {
namespace {

constexpr const char* kEvent = "input:wheel";
constexpr const char* kDragEvent = "input:drag";
constexpr const char* kMoveEvent = "input:mouse_move";

// Main-thread heartbeat. R.schedule.next_main / after_main used to drain only
// on gameplay-bus events, so with the player standing still nothing ran:
// respawn and charge timers waited until the hero moved. Input_Poll runs every
// frame on the game's main thread, menus and idle included, so it carries a
// throttled event the SDK pumps its main-thread queue from. 20 Hz is plenty
// for timers and keeps the cost of a Lua call into every mod state off the
// per-frame path. A busy Lua lock skips the beat; the next frame retries.
constexpr const char* kMainTickEvent = "rsmm:main_tick";
constexpr ULONGLONG kMainTickMs = 50;
ULONGLONG g_main_tick_at = 0;             // game main thread only

// Input manager field the window procedure stores the wheel direction in
// (+1 / -1, a dword) and Input_Poll zeroes once it has set the buttons.
constexpr std::uintptr_t kWheelOff = 0xa0;
// Button record flags (first byte of the 12-byte record).
constexpr std::uint8_t kHeld    = 0x04;
constexpr std::uint8_t kBlocked = 0x01;   // set while the manager's +0x60 countdown runs

// Key table (Sym::g_InputKeyRecords): one 12-byte record per key id. 89 is
// KEY_MouseButtonMiddle; Input_Poll writes it from GetAsyncKeyState(VK_MBUTTON)
// (evidence/mouse-drag-2026-11-11).
constexpr std::uintptr_t kRecStride = 0xc;
constexpr std::uint32_t kKeyMouseMiddle = 89;

// Sym::g_MouseState, the cursor record the game's UI update writes: f32 x, y at
// +0x00/+0x04, f32 width, height at +0x20/+0x24. Read whole, 0x28 bytes.
struct MouseState {
    float x, y, dx, dy, nx, ny, ndx, ndy, w, h;
};
static_assert(sizeof(MouseState) == 0x28, "g_MouseState is 0x28 bytes");
// Past this a coordinate is not a cursor: the record moved or is not set up yet.
constexpr float kPosLimit = 1.0e6f;

using Poll_fn = void (*)(void* mgr, const void* frame_time);
Poll_fn g_real = nullptr;
std::uintptr_t g_poll_va = 0;
std::uintptr_t g_rec_up = 0;
std::uintptr_t g_rec_down = 0;
std::uintptr_t g_rec_middle = 0;
std::uintptr_t g_mouse_state = 0;
std::uintptr_t g_lock_flag = 0;     // Sym::g_CursorLockFlag (u8)
std::uintptr_t g_lock_centre = 0;   // Sym::g_CursorLockCentre (f32 x, y; screen coordinates)

std::atomic<bool> g_armed{false};
std::atomic<std::uint64_t> g_up{0};
std::atomic<std::uint64_t> g_down{0};
std::atomic<std::int64_t> g_pending{0};     // net notches not yet delivered
std::atomic<bool> g_pending_blocked{false};  // the newest notch arrived while blocked
std::atomic<bool> g_logged_thread{false};

std::uintptr_t image_base() {
    HMODULE h = GetModuleHandleA("Ravenswatch.exe");
    if (!h) h = GetModuleHandleA(nullptr);
    return reinterpret_cast<std::uintptr_t>(h);
}

std::uintptr_t rebase(std::uintptr_t va) {
    return va - Sym::kPreferredBase + image_base();
}

void try_deliver() {
    // Nobody listening: drop the backlog so a mod that subscribes later does
    // not receive every notch of the session at once.
    if (!script_has_handler(kEvent)) {
        g_pending.store(0, std::memory_order_relaxed);
        return;
    }
    const std::int64_t n = g_pending.exchange(0, std::memory_order_acq_rel);
    if (n == 0) return;
    char json[192];
    std::snprintf(json, sizeof(json),
                  "{\"steps\":%lld,\"up\":%llu,\"down\":%llu,\"blocked\":%s}",
                  static_cast<long long>(n),
                  static_cast<unsigned long long>(g_up.load(std::memory_order_relaxed)),
                  static_cast<unsigned long long>(g_down.load(std::memory_order_relaxed)),
                  g_pending_blocked.load(std::memory_order_relaxed) ? "true" : "false");
    // Lua lock busy (the ticker or another thread is running a handler): put
    // the notches back and retry on the next frame rather than stall the game.
    if (!script_try_emit_event_json(kEvent, json))
        g_pending.fetch_add(n, std::memory_order_acq_rel);
}

// --- middle-button drag -------------------------------------------------------
//
// Everything below the atomics is game-thread state: only the poll detour
// touches it.

std::atomic<bool> g_drag_armed{false};
std::atomic<bool> g_drag_held{false};
std::atomic<float> g_drag_x{0.f}, g_drag_y{0.f}, g_drag_w{0.f}, g_drag_h{0.f};
std::atomic<std::uint64_t> g_drag_starts{0};
std::atomic<double> g_drag_sum_dx{0.0}, g_drag_sum_dy{0.0};   // single writer: the poll
std::atomic<bool> g_logged_drag{false};

enum Phase : std::uint8_t { kStart, kMove, kEnd };
constexpr const char* kPhaseName[] = {"start", "move", "end"};

struct DragItem {
    Phase phase;
    bool blocked;
    float dx, dy, x, y, w, h;
};

// Ordered backlog for Lua: start / move / end, consecutive moves merged. 16
// covers several clicks while the Lua lock is busy; overflow resyncs instead.
constexpr int kQueueCap = 16;
DragItem g_queue[kQueueCap];
int g_qlen = 0;

bool g_dragging = false;   // the game reports the middle button held
bool g_have_last = false;  // g_last_* hold a good position for this drag
float g_last_x = 0.f, g_last_y = 0.f;
bool g_queueing = false;   // this drag began with a handler: queue its items
bool g_lua_held = false;   // what Lua was last told: inside a drag or not
MouseState g_pos{};        // newest good read
bool g_pos_ok = false;

bool read_pos() {
    MouseState s{};
    if (!mem_load(g_mouse_state, &s)) return false;
    for (float v : {s.x, s.y, s.w, s.h})
        if (!std::isfinite(v) || std::fabs(v) > kPosLimit) return false;
    g_pos = s;
    g_pos_ok = true;
    g_drag_x.store(s.x, std::memory_order_relaxed);
    g_drag_y.store(s.y, std::memory_order_relaxed);
    g_drag_w.store(s.w, std::memory_order_relaxed);
    g_drag_h.store(s.h, std::memory_order_relaxed);
    return true;
}

DragItem item(Phase p, bool blocked, float dx = 0.f, float dy = 0.f) {
    return DragItem{p, blocked, dx, dy, g_pos.x, g_pos.y, g_pos.w, g_pos.h};
}

void push_raw(const DragItem& it) {
    if (g_qlen < kQueueCap) g_queue[g_qlen++] = it;
}

// Queue full: replace the backlog with the shortest sequence that takes Lua
// from what it was last told to the current state.
void resync(bool blocked) {
    g_qlen = 0;
    if (g_lua_held) push_raw(item(kEnd, blocked));
    if (g_dragging && g_queueing) push_raw(item(kStart, blocked));
}

void push(const DragItem& it) {
    if (!g_queueing) return;
    if (it.phase == kMove && g_qlen > 0 && g_queue[g_qlen - 1].phase == kMove) {
        DragItem& tail = g_queue[g_qlen - 1];
        tail.dx += it.dx;
        tail.dy += it.dy;
        tail.x = it.x; tail.y = it.y; tail.w = it.w; tail.h = it.h;
        tail.blocked = it.blocked;
        return;
    }
    if (g_qlen == kQueueCap) {
        resync(it.blocked);
        return;
    }
    g_queue[g_qlen++] = it;
}

void drag_move(bool blocked) {
    if (!read_pos()) return;   // no movement this frame; the next good read catches up
    if (!g_have_last) {
        g_last_x = g_pos.x; g_last_y = g_pos.y; g_have_last = true;
        return;
    }
    const float dx = g_pos.x - g_last_x, dy = g_pos.y - g_last_y;
    if (dx == 0.f && dy == 0.f) return;
    g_last_x = g_pos.x; g_last_y = g_pos.y;
    g_drag_sum_dx.store(g_drag_sum_dx.load(std::memory_order_relaxed) + dx, std::memory_order_relaxed);
    g_drag_sum_dy.store(g_drag_sum_dy.load(std::memory_order_relaxed) + dy, std::memory_order_relaxed);
    push(item(kMove, blocked, dx, dy));
}

void drag_begin(bool blocked) {
    g_dragging = true;
    g_drag_held.store(true, std::memory_order_relaxed);
    g_drag_starts.fetch_add(1, std::memory_order_relaxed);
    g_have_last = read_pos();
    if (g_have_last) { g_last_x = g_pos.x; g_last_y = g_pos.y; }
    // A drag that starts with nobody listening is not queued at all, so a mod
    // that subscribes mid-drag never gets a move without its start.
    g_queueing = script_has_handler(kDragEvent);
    push(item(kStart, blocked));
    hook_note_fire(g_poll_va);
    if (!g_logged_drag.exchange(true)) {
        char line[128];
        std::snprintf(line, sizeof(line), "[input] first middle drag seen on thread %lu",
                      static_cast<unsigned long>(GetCurrentThreadId()));
        Loader::get().log(line);
    }
}

void drag_end(bool blocked) {
    // Cleared before the push, so an overflow resync sees the drag as over.
    g_dragging = false;
    g_have_last = false;
    g_drag_held.store(false, std::memory_order_relaxed);
    push(item(kEnd, blocked));
}

void try_deliver_drag() {
    if (!script_has_handler(kDragEvent)) {
        g_qlen = 0;
        g_queueing = false;
        g_lua_held = false;
        return;
    }
    int sent = 0;
    for (; sent < g_qlen; ++sent) {
        const DragItem& it = g_queue[sent];
        char json[320];
        std::snprintf(json, sizeof(json),
                      "{\"phase\":\"%s\",\"button\":\"middle\",\"dx\":%.3f,\"dy\":%.3f,"
                      "\"x\":%.3f,\"y\":%.3f,\"w\":%.3f,\"h\":%.3f,\"blocked\":%s}",
                      kPhaseName[it.phase], it.dx, it.dy, it.x, it.y, it.w, it.h,
                      it.blocked ? "true" : "false");
        // Lua lock busy: the rest waits, in order, for a later poll.
        if (!script_try_emit_event_json(kDragEvent, json)) break;
        if (it.phase == kStart) g_lua_held = true;
        else if (it.phase == kEnd) g_lua_held = false;
    }
    if (sent == 0) return;
    for (int i = sent; i < g_qlen; ++i) g_queue[i - sent] = g_queue[i];
    g_qlen -= sent;
}

void drag_on_poll(bool locked) {
    std::uint8_t flags = 0;
    // An unreadable record counts as released: an open drag ends.
    const bool held = mem_load(g_rec_middle, &flags) && (flags & kHeld);
    const bool blocked = (flags & kBlocked) != 0;
    if (locked) {
        // The cursor is recentred every frame, so position differences are
        // not a drag: no start, and one in progress ends.
        if (g_dragging) drag_end(blocked);
    } else if (held && !g_dragging) {
        drag_begin(blocked);
    } else if (held) {
        drag_move(blocked);
    } else if (g_dragging) {
        drag_move(blocked);   // the movement up to the release frame
        drag_end(blocked);
    }
    if (g_qlen > 0) try_deliver_drag();
}

// --- mouse-look ---------------------------------------------------------------
//
// The game's UI update recentres the cursor and takes dx/dy against a centre
// point while a lock byte is set (see hook_input.h). Requests come from any
// thread; everything that touches the game's bytes or the OS cursor runs in the
// poll detour.

constexpr ULONGLONG kLookLeaseMs = 4000;
constexpr ULONGLONG kLookReleaseWaitMs = 250;   // unload waits this long for the game thread

std::atomic<bool> g_look_armed{false};
std::atomic<bool> g_look_requested{false};
std::atomic<bool> g_look_hide{false};
std::atomic<bool> g_look_menu{false};
std::atomic<ULONGLONG> g_look_lease{0};     // GetTickCount64 deadline
std::atomic<bool> g_look_active{false};
std::atomic<bool> g_look_paused{false};
std::atomic<bool> g_look_hidden{false};
std::atomic<bool> g_logged_look{false};

// Game-thread state.
HWND g_hwnd = nullptr;
std::atomic<bool> g_lock_written{false};   // the lock byte is 1 because of us (poll + unload paths)
std::atomic<std::uint64_t> g_look_gen{0};          // id of the current request
std::atomic<std::uint64_t> g_look_release_seq{0};  // bumped by each poll that released for "not wanted"

struct FindCtx { DWORD pid; HWND best; long long area; };

BOOL CALLBACK find_window_cb(HWND h, LPARAM lp) {
    auto* c = reinterpret_cast<FindCtx*>(lp);
    DWORD pid = 0;
    GetWindowThreadProcessId(h, &pid);
    if (pid != c->pid || !IsWindowVisible(h) || GetWindow(h, GW_OWNER) != nullptr) return TRUE;
    RECT rc{};
    if (!GetClientRect(h, &rc)) return TRUE;
    const long long area = static_cast<long long>(rc.right) * rc.bottom;
    if (area > c->area) { c->area = area; c->best = h; }
    return TRUE;
}

// The game's window: the largest visible, unowned top-level window of this
// process. Cached; looked up again when it goes away.
HWND game_window() {
    if (g_hwnd && IsWindow(g_hwnd)) return g_hwnd;
    FindCtx c{GetCurrentProcessId(), nullptr, 0};
    EnumWindows(find_window_cb, reinterpret_cast<LPARAM>(&c));
    g_hwnd = c.best;
    return g_hwnd;
}

bool look_wanted() {
    return g_look_requested.load(std::memory_order_relaxed) &&
           GetTickCount64() < g_look_lease.load(std::memory_order_relaxed);
}

// Polls whose mouse-move samples are dropped after the lock byte changes: the
// poll of the change, and the next two UI updates (the first of them differences
// the cursor against a previous position left in the other frame of reference).
constexpr int kLockSettlePolls = 3;
std::atomic<int> g_lock_settle{0};

void write_lock(std::uint8_t v) {
    if (!mem_writable(reinterpret_cast<const void*>(g_lock_flag), 1)) return;
    auto* p = reinterpret_cast<volatile std::uint8_t*>(g_lock_flag);
    if ((*p != 0) != (v != 0)) g_lock_settle.store(kLockSettlePolls, std::memory_order_relaxed);
    *p = v;
}

void set_hidden(bool hide) {
    if (hide == g_look_hidden.load(std::memory_order_relaxed)) return;
    ShowCursor(hide ? FALSE : TRUE);
    g_look_hidden.store(hide, std::memory_order_relaxed);
}

// Release: lock byte 0, cursor shown. Only touches what we changed.
void look_release() {
    if (g_lock_written.exchange(false)) write_lock(0);
    set_hidden(false);
    g_look_active.store(false, std::memory_order_relaxed);
}

void look_on_poll() {
    if (!look_wanted()) {
        g_look_paused.store(false, std::memory_order_relaxed);
        look_release();
        g_look_release_seq.fetch_add(1, std::memory_order_release);
        return;
    }
    HWND hw = game_window();
    RECT rc{};
    POINT centre{};
    bool ok = hw && !IsIconic(hw) && GetForegroundWindow() == hw && GetClientRect(hw, &rc);
    const bool menu = g_look_menu.load(std::memory_order_relaxed);
    if (ok) {
        centre = {rc.right / 2, rc.bottom / 2};
        ok = rc.right > 0 && rc.bottom > 0 && ClientToScreen(hw, &centre);
    }
    // Not foreground / minimised / menu open: released, resumes by itself.
    if (!ok || menu) {
        g_look_paused.store(true, std::memory_order_relaxed);
        look_release();
        return;
    }
    g_look_paused.store(false, std::memory_order_relaxed);
    if (!mem_writable(reinterpret_cast<const void*>(g_lock_centre), 2 * sizeof(float))) {
        look_release();
        return;
    }
    auto* c = reinterpret_cast<volatile float*>(g_lock_centre);
    c[0] = static_cast<float>(centre.x);
    c[1] = static_cast<float>(centre.y);
    // Engage or resume: park the cursor on the centre first, so the first locked
    // delta (cursor - centre) starts from zero, not from where the menu left it.
    if (!g_lock_written.load()) SetCursorPos(centre.x, centre.y);
    write_lock(1);
    g_lock_written.store(true);
    set_hidden(g_look_hide.load(std::memory_order_relaxed));
    g_look_active.store(true, std::memory_order_relaxed);
    if (!g_logged_look.exchange(true)) {
        char line[128];
        std::snprintf(line, sizeof(line), "[input] mouse-look engaged for the first time on thread %lu",
                      static_cast<unsigned long>(GetCurrentThreadId()));
        Loader::get().log(line);
    }
}

// --- mouse move ---------------------------------------------------------------

std::atomic<bool> g_move_armed{false};

// Game-thread state: movement not yet delivered, in order. Consecutive polls
// merge only when `locked` and `blocked` match, so Lua never sees a delta from
// an unlocked poll labelled locked (or blocked movement labelled free).
struct MoveItem {
    double dx, dy;
    float x, y, w, h;
    bool locked, blocked;
};
constexpr int kMoveCap = 16;
MoveItem g_mm_queue[kMoveCap];
int g_mm_len = 0;

void move_push(const MoveItem& it) {
    if (g_mm_len > 0) {
        MoveItem& tail = g_mm_queue[g_mm_len - 1];
        const bool same = tail.locked == it.locked && tail.blocked == it.blocked;
        // Full: fold into the tail rather than drop movement (the labels then
        // follow the newest sample; only reachable after kMoveCap label changes
        // with Lua busy throughout).
        if (same || g_mm_len == kMoveCap) {
            tail.dx += it.dx; tail.dy += it.dy;
            tail.x = it.x; tail.y = it.y; tail.w = it.w; tail.h = it.h;
            tail.locked = it.locked; tail.blocked = it.blocked;
            return;
        }
    }
    g_mm_queue[g_mm_len++] = it;
}

void move_on_poll(bool locked) {
    if (!script_has_handler(kMoveEvent)) {
        g_mm_len = 0;
        return;
    }
    MouseState s{};
    if (mem_load(g_mouse_state, &s)) {
        bool good = true;
        for (float v : {s.x, s.y, s.w, s.h, s.dx, s.dy})
            if (!std::isfinite(v) || std::fabs(v) > kPosLimit) good = false;
        if (good && (s.dx != 0.f || s.dy != 0.f)) {
            std::uint8_t flags = 0;
            mem_load(g_rec_middle, &flags);
            move_push(MoveItem{s.dx, s.dy, s.x, s.y, s.w, s.h, locked, (flags & kBlocked) != 0});
        }
    }
    int sent = 0;
    for (; sent < g_mm_len; ++sent) {
        const MoveItem& it = g_mm_queue[sent];
        char json[256];
        std::snprintf(json, sizeof(json),
                      "{\"dx\":%.3f,\"dy\":%.3f,\"x\":%.3f,\"y\":%.3f,\"w\":%.3f,\"h\":%.3f,"
                      "\"locked\":%s,\"blocked\":%s}",
                      it.dx, it.dy, it.x, it.y, it.w, it.h,
                      it.locked ? "true" : "false", it.blocked ? "true" : "false");
        // Lua lock busy: the rest waits, in order, for a later poll.
        if (!script_try_emit_event_json(kMoveEvent, json)) break;
    }
    if (sent == 0) return;
    for (int i = sent; i < g_mm_len; ++i) g_mm_queue[i - sent] = g_mm_queue[i];
    g_mm_len -= sent;
}

// --- pressing a key (R.input.press) -----------------------------------------
//
// The poll rewrites every key record each frame from the real devices: it
// clears "pressed" (0x8) and "released" (0x10), adds the frame time to a held
// key's held time, sets held + pressed (0x4 | 0x8) on the frame a key goes down
// (held time 0, +8 = the frame's clock) and released (0x10, held off) on the
// frame it comes up. A press is written after the poll in the same shape, so a
// reader cannot tell it from a person's: down, held for its time, then up.
// While a press holds a key the real device reads "up", so each poll marks it
// released again; the write after the poll puts held back. The poll's skip
// branch leaves records as they were, so the release is written by us too.

constexpr std::uint8_t kPressed  = 0x08;
constexpr std::uint8_t kReleased = 0x10;
// Record ids 0..262: the last pad block ends at record 263 (0x107, "no key").
constexpr std::uint32_t kKeyCount = 0x107;
constexpr int kPressSlots = 8;
// A press holds at most this long: an agent's script asks for seconds, and a
// typo must not leave a key held for the rest of the run.
constexpr float kPressMaxSeconds = 30.f;

struct Press {
    std::uint32_t key;
    float left;      // seconds of game time still to hold
    bool started;    // the down frame has been written
};

std::atomic<bool> g_press_armed{false};
std::uintptr_t g_key_table = 0;
std::mutex g_press_mx;                  // guards g_press_req / g_press_nreq
Press g_press_req[kPressSlots];
int g_press_nreq = 0;
Press g_press[kPressSlots];             // game thread only
int g_npress = 0;
std::uint32_t g_release[kPressSlots];   // game thread only: keys to let go next poll
int g_nrelease = 0;
// Keys a press of ours let go this poll, for the edge log: the release list is
// emptied before the edges are read, and the up edge shows on this poll.
std::uint32_t g_let_go[kPressSlots];    // game thread only
int g_nlet_go = 0;

std::uint8_t* key_record(std::uint32_t key) {
    return reinterpret_cast<std::uint8_t*>(g_key_table + key * kRecStride);
}

void press_on_poll(const void* frame_time) {
    float ft[2] = {0.f, 0.f};
    if (!frame_time || !mem_load(reinterpret_cast<std::uintptr_t>(frame_time), &ft)
        || !std::isfinite(ft[0]) || ft[0] < 0.f) {
        ft[0] = 0.f;
    }
    // Take new requests; a busy lock waits for the next frame.
    if (g_press_mx.try_lock()) {
        for (int i = 0; i < g_press_nreq; ++i) {
            const Press& r = g_press_req[i];
            int at = -1;
            for (int j = 0; j < g_npress; ++j)
                if (g_press[j].key == r.key) at = j;
            if (at < 0 && g_npress < kPressSlots) at = g_npress++;
            if (at >= 0) g_press[at] = r;
            for (int j = 0; j < g_nrelease;) {     // pressed again before its release
                if (g_release[j] == r.key) {
                    --g_nrelease;
                    g_release[j] = g_release[g_nrelease];
                } else {
                    ++j;
                }
            }
        }
        g_press_nreq = 0;
        g_press_mx.unlock();
    }
    for (int i = 0; i < g_nrelease; ++i) {
        std::uint8_t* rec = key_record(g_release[i]);
        if (*rec & kHeld) *rec = static_cast<std::uint8_t>((*rec & ~(kHeld | kPressed)) | kReleased);
        g_let_go[i] = g_release[i];
    }
    g_nlet_go = g_nrelease;
    g_nrelease = 0;
    for (int i = 0; i < g_npress;) {
        Press& p = g_press[i];
        std::uint8_t* rec = key_record(p.key);
        if (!p.started) {
            *rec = static_cast<std::uint8_t>((*rec | kHeld | kPressed) & ~kReleased);
            *reinterpret_cast<float*>(rec + 4) = 0.f;
            *reinterpret_cast<float*>(rec + 8) = ft[1];
            p.started = true;
        } else {
            *rec = static_cast<std::uint8_t>((*rec | kHeld) & ~(kPressed | kReleased));
            p.left -= ft[0];
        }
        if (p.left <= 0.f) {
            if (g_nrelease < kPressSlots) g_release[g_nrelease++] = p.key;
            --g_npress;
            g_press[i] = g_press[g_npress];
        } else {
            ++i;
        }
    }
}

// --- the key edge log (R.observe) -----------------------------------------
//
// After the poll, and after a press of ours is written, every key record's
// held bit is compared with the last poll's: a change is an edge. Comparing
// held, not the pressed/released flags, keeps the poll's skip branch (which
// leaves flags as they were) from reporting one press twice. A key a press of
// ours holds, or let go this poll, is marked `ours`.

std::atomic<bool> g_edges_on{false};
bool g_edges_primed = false;              // game thread: g_was_held is this session's
std::uint8_t g_was_held[kKeyCount];       // game thread only
std::mutex g_edges_mx;                    // guards the ring
InputEdge g_edges[kEdgeLogSize];
std::uint32_t g_edge_seq = 0;             // last seq written

bool held_by_us(std::uint32_t key) {
    for (int i = 0; i < g_npress; ++i) if (g_press[i].key == key) return true;
    for (int i = 0; i < g_nrelease; ++i) if (g_release[i] == key) return true;
    for (int i = 0; i < g_nlet_go; ++i) if (g_let_go[i] == key) return true;
    return false;
}

void edges_on_poll() {
    if (!g_edges_on.load(std::memory_order_relaxed)) {
        g_edges_primed = false;
        return;
    }
    if (!g_press_armed.load(std::memory_order_relaxed)) return;   // table unchecked
    const double t = script_now_seconds();
    InputEdge found[16];
    int n = 0;
    for (std::uint32_t key = 1; key < kKeyCount; ++key) {
        const std::uint8_t held = (*key_record(key) & kHeld) ? 1 : 0;
        // The first poll after turning on only learns what is already held.
        if (g_edges_primed && held != g_was_held[key] && n < 16) {
            found[n++] = InputEdge{0, static_cast<std::uint16_t>(key), held != 0,
                                   held_by_us(key), t};
        }
        g_was_held[key] = held;
    }
    g_edges_primed = true;
    if (n == 0) return;
    std::lock_guard<std::mutex> lk(g_edges_mx);
    for (int i = 0; i < n; ++i) {
        found[i].seq = ++g_edge_seq;
        g_edges[found[i].seq % kEdgeLogSize] = found[i];
    }
}

// The poll updates the input actions (menus: Menu::Validate, Cancel, ...)
// itself, right after it rewrites the records from the devices, so a record
// written after the poll never reaches them: the next poll overwrites it first.
// The press is written at the first action update of each poll instead, and
// after the poll when no action ran (or that hook is not live).
using ActionUpdate_fn = void (*)(void* action, const void* frame_time);
ActionUpdate_fn g_real_action = nullptr;
std::uintptr_t g_action_va = 0;
bool g_press_due = false;                 // game thread: this poll's press not yet written

void detour_action(void* action, const void* frame_time) {
    if (g_press_due) {
        g_press_due = false;
        press_on_poll(frame_time);
    }
    g_real_action(action, frame_time);
}

void detour_poll(void* mgr, const void* frame_time) {
    // Guarded even though `mgr` is the poll's own `this`: the offset is RE-derived
    // and goes stale on a patch. One VirtualQuery per frame.
    const auto field = reinterpret_cast<std::uintptr_t>(mgr) + kWheelOff;
    std::int32_t pre = 0;
    if (mgr == nullptr || !mem_load(field, &pre)) pre = 0;

    g_press_due = g_press_armed.load(std::memory_order_relaxed);
    g_real(mgr, frame_time);
    if (g_press_due) {
        g_press_due = false;
        press_on_poll(frame_time);
    }
    edges_on_poll();
    g_nlet_go = 0;                        // this poll's releases only
    // Mod keybinds: registration on the first polls, then presses (hook_keybinds.cpp).
    keybinds_on_poll();
    hud_on_main_poll();

    const ULONGLONG now = GetTickCount64();
    if (now - g_main_tick_at >= kMainTickMs && script_has_handler(kMainTickEvent)
        && script_try_emit_event_json(kMainTickEvent, "{}")) {
        g_main_tick_at = now;
    }

    if (pre != 0) {
        hook_note_fire(g_poll_va);
        if (!g_logged_thread.exchange(true)) {
            char line[128];
            std::snprintf(line, sizeof(line),
                          "[input] first wheel notch seen on thread %lu",
                          static_cast<unsigned long>(GetCurrentThreadId()));
            Loader::get().log(line);
        }
        // Count it only when the poll really consumed it (+0xa0 back to 0) and
        // the matching virtual button reads held. A skipped mouse block (the
        // poll's skip branch) leaves the record as it was, and the notch is lost
        // for the game's readers too.
        std::int32_t post = 1;
        std::uint8_t flags = 0;
        const std::uintptr_t rec = pre > 0 ? g_rec_up : g_rec_down;
        if (mem_load(field, &post) && post == 0 && mem_load(rec, &flags) && (flags & kHeld)) {
            (pre > 0 ? g_up : g_down).fetch_add(1, std::memory_order_relaxed);
            g_pending.fetch_add(pre > 0 ? 1 : -1, std::memory_order_acq_rel);
            g_pending_blocked.store((flags & kBlocked) != 0, std::memory_order_relaxed);
        }
    }
    if (g_pending.load(std::memory_order_relaxed) != 0) try_deliver();

    // The byte as the game's UI update last saw it, before we change it below.
    bool game_locked = false;
    if (g_look_armed.load(std::memory_order_relaxed)) {
        std::uint8_t lk = 0;
        game_locked = mem_load(g_lock_flag, &lk) && lk != 0;
        look_on_poll();
    }
    if (g_drag_armed.load(std::memory_order_relaxed))
        drag_on_poll(game_locked || g_look_active.load(std::memory_order_relaxed));
    if (g_move_armed.load(std::memory_order_relaxed)) {
        // Lock byte changed recently: the delta is measured across two frames of
        // reference. Drop it and anything queued, so nothing is merged or relabelled.
        const int settle = g_lock_settle.load(std::memory_order_relaxed);
        if (settle > 0) {
            g_lock_settle.store(settle - 1, std::memory_order_relaxed);
            g_mm_len = 0;
        } else {
            move_on_poll(game_locked);
        }
    }
}

} // namespace

bool input_armed() { return g_armed.load(std::memory_order_acquire); }

bool game_close() {
    // A fresh lookup, not game_window(): that cache belongs to the game thread.
    FindCtx c{GetCurrentProcessId(), nullptr, 0};
    EnumWindows(find_window_cb, reinterpret_cast<LPARAM>(&c));
    if (!c.best) return false;
    Loader::get().log("[input] closing the game window (WM_CLOSE, as Alt+F4)");
    return PostMessageW(c.best, WM_CLOSE, 0, 0) != 0;
}

bool input_press(std::uint32_t key, float seconds) {
    if (!g_press_armed.load(std::memory_order_acquire)) return false;
    if (key == 0 || key >= kKeyCount || !std::isfinite(seconds)) return false;
    const float left = seconds < 0.f ? 0.f : (seconds > kPressMaxSeconds ? kPressMaxSeconds : seconds);
    std::lock_guard<std::mutex> lk(g_press_mx);
    for (int i = 0; i < g_press_nreq; ++i) {
        if (g_press_req[i].key == key) { g_press_req[i].left = left; return true; }
    }
    if (g_press_nreq >= kPressSlots) return false;
    g_press_req[g_press_nreq++] = Press{key, left, false};
    return true;
}

void input_edges_enable(bool on) { g_edges_on.store(on, std::memory_order_relaxed); }

int input_edges_since(std::uint32_t since, InputEdge* out, int max) {
    if (!out || max <= 0) return 0;
    std::lock_guard<std::mutex> lk(g_edges_mx);
    const std::uint32_t last = g_edge_seq;
    std::uint32_t first = since + 1;
    // Older than the ring holds: start at the oldest kept.
    if (last >= static_cast<std::uint32_t>(kEdgeLogSize)
        && first <= last - kEdgeLogSize) first = last - kEdgeLogSize + 1;
    int n = 0;
    for (std::uint32_t seq = first; seq <= last && n < max; ++seq)
        out[n++] = g_edges[seq % kEdgeLogSize];
    return n;
}

void input_wheel_totals(std::uint64_t* up, std::uint64_t* down) {
    if (up) *up = g_up.load(std::memory_order_relaxed);
    if (down) *down = g_down.load(std::memory_order_relaxed);
}

bool input_drag_armed() { return g_drag_armed.load(std::memory_order_acquire); }

bool input_drag_state(InputDragState* out) {
    if (!out || !input_drag_armed()) return false;
    out->held = g_drag_held.load(std::memory_order_relaxed);
    out->x = g_drag_x.load(std::memory_order_relaxed);
    out->y = g_drag_y.load(std::memory_order_relaxed);
    out->w = g_drag_w.load(std::memory_order_relaxed);
    out->h = g_drag_h.load(std::memory_order_relaxed);
    out->drags = g_drag_starts.load(std::memory_order_relaxed);
    out->dx = g_drag_sum_dx.load(std::memory_order_relaxed);
    out->dy = g_drag_sum_dy.load(std::memory_order_relaxed);
    return true;
}

bool input_look_armed() { return g_look_armed.load(std::memory_order_acquire); }

std::uint64_t input_look_request(bool on, bool hide) {
    if (!input_look_armed()) return 0;
    const std::uint64_t id = g_look_gen.fetch_add(1, std::memory_order_acq_rel) + 1;
    g_look_hide.store(hide, std::memory_order_relaxed);
    g_look_lease.store(GetTickCount64() + kLookLeaseMs, std::memory_order_relaxed);
    g_look_requested.store(on, std::memory_order_release);
    return id;
}

void input_look_refresh(bool menu_open, std::uint64_t request_id) {
    // A refresh from a superseded request (another mod asked since) must not
    // renew the lease or steer the menu state. id 0 = an SDK from before ids.
    if (request_id != 0 && request_id != g_look_gen.load(std::memory_order_acquire)) return;
    g_look_menu.store(menu_open, std::memory_order_relaxed);
    if (g_look_requested.load(std::memory_order_relaxed))
        g_look_lease.store(GetTickCount64() + kLookLeaseMs, std::memory_order_relaxed);
}

bool input_look_state(InputLookState* out) {
    if (!out || !input_look_armed()) return false;
    out->requested = look_wanted();
    out->active = g_look_active.load(std::memory_order_relaxed);
    out->paused = out->requested && g_look_paused.load(std::memory_order_relaxed);
    out->hidden = g_look_hidden.load(std::memory_order_relaxed);
    return true;
}

void input_look_shutdown() {
    if (!g_lock_flag) return;
    // Unload runs off the game thread, and ShowCursor's count is per thread, so
    // a hide we made can only be undone there. Turn the request off and let the
    // next poll do the release (lock byte 0, cursor shown), then wait for it.
    const std::uint64_t seq = g_look_release_seq.load(std::memory_order_acquire);
    g_look_requested.store(false, std::memory_order_release);
    const ULONGLONG deadline = GetTickCount64() + kLookReleaseWaitMs;
    while (g_look_release_seq.load(std::memory_order_acquire) == seq &&
           GetTickCount64() < deadline)
        Sleep(5);
    // The poll never came (game thread stalled): clear the byte ourselves. The
    // cursor count cannot be balanced from here.
    if (g_look_release_seq.load(std::memory_order_acquire) == seq) {
        if (g_lock_written.exchange(false)) write_lock(0);
        g_look_active.store(false, std::memory_order_relaxed);
        Loader::get().log("[input] mouse-look release: no poll within the wait; lock byte "
                          "cleared from the unload thread");
    }
}

bool install_input_hooks() {
    // Fail closed on an unfingerprinted build: the button records and the
    // cursor record are raw VAs, and on another build they name other bytes.
    if (!Loader::get().va_globals_trusted()) {
        Loader::get().log("[input] not arming: VA globals are not trusted on this game "
                          "build, so the wheel button records cannot be located");
        return false;
    }
    g_rec_up = rebase(Sym::g_InputMouseWheelUp);
    g_rec_down = rebase(Sym::g_InputMouseWheelDown);
    std::uint8_t probe = 0;
    if (!mem_load(g_rec_up, &probe) || !mem_load(g_rec_down, &probe)) {
        Loader::get().log("[input] not arming: wheel button records are not readable");
        return false;
    }
    const bool ok = hook_install("input", "input poll", Sym::Input_Poll_Pattern,
                                 reinterpret_cast<void*>(&detour_poll),
                                 reinterpret_cast<void**>(&g_real), &g_poll_va);
    g_armed.store(ok, std::memory_order_release);
    if (!ok) return false;

    // The middle drag rides on the same detour. Its records failing to read
    // leaves the wheel working and only the drag off.
    g_rec_middle = rebase(Sym::g_InputKeyRecords) + kKeyMouseMiddle * kRecStride;
    g_mouse_state = rebase(Sym::g_MouseState);
    MouseState ms{};
    if (mem_load(g_rec_middle, &probe) && mem_load(g_mouse_state, &ms)) {
        g_drag_armed.store(true, std::memory_order_release);
    } else {
        Loader::get().log("[input] middle drag not armed: the middle-button or cursor "
                          "record is not readable");
    }

    // Presses write the key table after the poll: the whole table must be writable.
    g_key_table = rebase(Sym::g_InputKeyRecords);
    if (mem_writable(reinterpret_cast<const void*>(g_key_table), kKeyCount * kRecStride)) {
        g_press_armed.store(true, std::memory_order_release);
        if (!hook_install("input", "input action update", Sym::InputAction_Update_Pattern,
                          reinterpret_cast<void*>(&detour_action),
                          reinterpret_cast<void**>(&g_real_action), &g_action_va)) {
            Loader::get().log("[input] input action hook not live: presses reach the "
                              "game after the poll only, so menus do not see them "
                              "(an older pattern DB? `rsmm update-data`)");
        }
    } else {
        Loader::get().log("[input] presses not armed: the key table is not writable");
    }

    // Mouse-look and the move event: the lock byte and centre must be writable
    // and the cursor record readable. Any failure leaves them off, lock byte 0.
    g_lock_flag = rebase(Sym::g_CursorLockFlag);
    g_lock_centre = rebase(Sym::g_CursorLockCentre);
    if (mem_load(g_mouse_state, &ms)) g_move_armed.store(true, std::memory_order_release);
    if (g_move_armed.load(std::memory_order_relaxed) &&
        mem_load(g_lock_flag, &probe) &&
        mem_writable(reinterpret_cast<const void*>(g_lock_flag), 1) &&
        mem_writable(reinterpret_cast<const void*>(g_lock_centre), 2 * sizeof(float))) {
        g_look_armed.store(true, std::memory_order_release);
    } else {
        Loader::get().log("[input] mouse-look not armed: the cursor lock byte, centre "
                          "or cursor record is not accessible");
    }
    return true;
}

} // namespace rsmm
