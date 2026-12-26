// R.ui: what the game's UI is showing. See hook_ui_state.h for the design;
// RE notes on the two runners are in data/symbols.json
// (EntityComponent_RunActivate / EntityComponent_RunDeactivate).

#include "hook_ui_state.h"
#include "ui_event_order.h"

#include <windows.h>

#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <unordered_map>
#include <string>
#include <string_view>
#include <vector>

#include "fn_resolver.h"
#include "hook_util.h"
#include "loader.h"
#include "mem_safe.h"
#include "script_lua.h"
#include "symbols.gen.h"
#include "symbols_api.gen.h"   // GENERATED: engine:: typed accessors

namespace rsmm {
namespace {

// The component flags byte the runners keep (see the symbol notes): bit 0x08
// is "active", set by RunActivate and cleared by RunDeactivate.
constexpr std::size_t kFlagsOff = 0x64;
constexpr std::uint8_t kActiveBit = 0x08;

struct UiClass {
    const char* rtti;    // demangled RTTI class name
    const char* label;   // what R.ui reports
    UiKind kind;
    std::uintptr_t vft;  // runtime vftable, 0 = not found on this build
};

// The kinds PR #110 tracks, plus the book's pages. Names from the b9c3642884a8 RTTI corpus
// (docs/_re/out_new/vftables.jsonl). A class missing on a future build is
// skipped, not fatal.
UiClass g_classes[] = {
    {"oCDtEntityCpntEscapeGameMenuUiController",     "EscapeGameMenu",    UiKind::Menu, 0},
    {"oCDtEntityCpntMainMenuUiController",           "MainMenu",          UiKind::Root, 0},
    {"oCDtEntityCpntSelectionMenuUiController",      "SelectionMenu",     UiKind::Menu, 0},
    {"oCDtEntityCpntSandmanMenuUiController",        "SandmanMenu",       UiKind::Menu, 0},
    // The map screen opens InventoryMenu (probe run, 2026-12-01).
    {"oe::dt::InventoryMenuUiControllerEntityCpnt",  "InventoryMenu",     UiKind::Menu, 0},
    {"oe::dt::MagicMirrorMenuUiControllerEntityCpnt", "MagicMirrorMenu",  UiKind::Menu, 0},
    {"oe::dt::SocialOptionsMenuUiControllerEntityCpnt", "SocialOptionsMenu", UiKind::Menu, 0},
    {"oCDtEntityCpntBookMenuUiController",           "BookMenu",          UiKind::Root, 0},
    {"oCEntityCpntModalUiController",                "Modal",             UiKind::Modal, 0},
    {"oe::dt::EULAModalUiControllerEntityCpnt",      "EULAModal",         UiKind::Modal, 0},
    {"oe::dt::MultiplayerModalUiControllerEntityCpnt", "MultiplayerModal", UiKind::Modal, 0},
    {"oe::dt::MyNaconModalUiControllerEntityCpnt",   "MyNaconModal",      UiKind::Modal, 0},
    {"oCDtEntityCpntLoadingScreenUiController",      "LoadingScreen",     UiKind::Loading, 0},
    // The book's pages (b9c3 RTTI; most override slot 28 with a show of
    // their own, i.e. the game activates each page as it is shown).
    {"oCDtEntityCpntPlayBookPageUiController",       "PlayPage",          UiKind::Page, 0},
    {"oCDtEntityCpntSelectHeroBookPageUiController", "HeroSelectPage",    UiKind::Page, 0},
    {"oe::dt::EntityCpntHeroMetaBookPageUiController", "HeroPage",        UiKind::Page, 0},
    {"oe::dt::HeroStoryPageUiControllerEntityCpnt",  "HeroStoryPage",     UiKind::Page, 0},
    {"oe::dt::MerlinAbilitiesMetaBookPageUiControllerEntityCpnt", "MerlinAbilitiesPage", UiKind::Page, 0},
    {"oe::dt::EntityCpntCompendiumBookPageUiController", "CompendiumPage", UiKind::Page, 0},
    {"oe::dt::HeroesCompendiumPageUiControllerEntityCpnt", "HeroesCompendiumPage", UiKind::Page, 0},
    {"oe::dt::MagicalObjectsCompendiumPageUiControllerEntityCpnt", "ItemsCompendiumPage", UiKind::Page, 0},
    {"oe::dt::MemoriesCompendiumPageUiControllerEntityCpnt", "MemoriesCompendiumPage", UiKind::Page, 0},
    {"oe::dt::TutoCompendiumPageEntityCpnt",         "TutorialPage",      UiKind::Page, 0},
    {"oe::dt::ChallengesPageUiControllerEntityCpnt", "ChallengesPage",    UiKind::Page, 0},
    {"oe::dt::SelectChallengePageUiControllerEntityCpnt", "SelectChallengePage", UiKind::Page, 0},
    {"oe::dt::CustomizeChallengePageUiControllerEntityCpnt", "CustomizeChallengePage", UiKind::Page, 0},
    {"oe::dt::SocialBookPageEntityCpnt",             "SocialPage",        UiKind::Page, 0},
    {"oe::dt::BookOptionsUiControllerEntityCpnt",    "OptionsPage",       UiKind::Page, 0},
    {"oe::dt::EntityCpntRecapBookPage",              "RecapPage",         UiKind::Page, 0},
    {"oe::dt::EntityCpntPlayerResultStatBookPage",   "ResultStatsPage",   UiKind::Page, 0},
    {"oe::dt::EntityCpntBookScoreUiController",      "ScorePage",         UiKind::Page, 0},
    {"oCDtEntityCpntCinematicUiController",          "Cinematic",         UiKind::Cinematic, 0},
};
constexpr std::size_t kClassCount = sizeof(g_classes) / sizeof(g_classes[0]);

// The vftables found, packed for the hot-path compare (the detour runs for
// every component in the game).
std::uintptr_t g_vfts[kClassCount] = {};
const UiClass* g_vft_class[kClassCount] = {};
std::size_t g_vft_count = 0;

using Run_t = void (*)(void*);
Run_t g_real_activate = nullptr;
Run_t g_real_deactivate = nullptr;

using SetModeState_t = void (*)(void*, void*, void*, void*);
SetModeState_t g_real_set_mode = nullptr;

using SkillSelState_t = void (*)(void*, std::int32_t);
SkillSelState_t g_real_skill_sel = nullptr;

// LevelGs state-machine detours (quit-to-menu loading); all arguments pass through.
using LevelGsState_t = void (*)(void*, std::int32_t, float*);
using LevelGsLeave_t = void (*)(void*, void*);
LevelGsState_t g_real_spawn_ui_out = nullptr;
LevelGsState_t g_real_despawn_ui_out = nullptr;
LevelGsLeave_t g_real_leave = nullptr;

// BookMenu's mode state machine sits at BM+0x68; the page fields are b9c3
// offsets (static RE 2026-11-14): current page BM+0x1e0, and a page's open
// child (Credits under Settings) at page+0xd8.
constexpr std::uintptr_t kBmStateOff = 0x68;
constexpr std::size_t kBmReadSize = 0x80;      // covers the state machine
constexpr std::uintptr_t kBmPageOff = 0x1e0;
constexpr std::uintptr_t kPageChildOff = 0xd8;
constexpr int kMaxChildDepth = 8;

std::mutex g_arm_mu;
std::atomic<bool> g_armed{false};
std::string g_arm_why;

// ---- RTTI: class name -> vftable --------------------------------------------

struct Section { std::uintptr_t lo, hi; };

bool image_sections(std::uintptr_t base, Section* rdata, Section* data) {
    auto* dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return false;
    auto* nt = reinterpret_cast<const IMAGE_NT_HEADERS64*>(base + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE) return false;
    auto* sec = IMAGE_FIRST_SECTION(nt);
    bool got_r = false, got_d = false;
    for (unsigned i = 0; i < nt->FileHeader.NumberOfSections; ++i) {
        char name[9] = {};
        std::memcpy(name, sec[i].Name, 8);
        Section s{base + sec[i].VirtualAddress,
                  base + sec[i].VirtualAddress + sec[i].Misc.VirtualSize};
        if (std::strcmp(name, ".rdata") == 0) { *rdata = s; got_r = true; }
        if (std::strcmp(name, ".data") == 0)  { *data = s;  got_d = true; }
    }
    return got_r && got_d;
}

// "oe::dt::Foo" -> ".?AVFoo@dt@oe@@" (MSVC type descriptor name).
std::string mangle(std::string_view name) {
    std::vector<std::string_view> parts;
    std::size_t at = 0;
    while (true) {
        std::size_t p = name.find("::", at);
        parts.push_back(name.substr(at, p == std::string_view::npos ? p : p - at));
        if (p == std::string_view::npos) break;
        at = p + 2;
    }
    std::string out = ".?AV";
    out += parts.back();
    for (std::size_t i = parts.size() - 1; i-- > 0;) {
        out += '@';
        out += parts[i];
    }
    out += "@@";
    return out;
}

std::uintptr_t find_bytes(const Section& s, const char* needle, std::size_t n) {
    if (s.hi - s.lo < n) return 0;
    const auto* p = reinterpret_cast<const char*>(s.lo);
    const auto* end = reinterpret_cast<const char*>(s.hi) - n;
    for (; p <= end; ++p) {
        if (*p == needle[0] && std::memcmp(p, needle, n) == 0)
            return reinterpret_cast<std::uintptr_t>(p);
    }
    return 0;
}

// x64 MSVC RTTI: TypeDescriptor {vftable*, spare, char name[]} lives in .data;
// CompleteObjectLocator {u32 signature=1, u32 offset, u32 cdOffset,
// u32 typeDescriptorRVA, u32 classDescriptorRVA, u32 selfRVA} in .rdata; the
// qword just before a vftable points at its COL. Only the primary vftable
// (offset 0) is wanted: a component's first qword.
std::uintptr_t find_vftable(std::uintptr_t base, const Section& rdata, const Section& data,
                            const char* rtti) {
    const std::string name = mangle(rtti);
    // name + its terminator, so "Modal" does not match "ModalFoo"
    std::uintptr_t str = find_bytes(data, name.c_str(), name.size() + 1);
    if (str == 0) return 0;
    const std::uint32_t td_rva = static_cast<std::uint32_t>(str - 0x10 - base);
    std::uintptr_t col = 0;
    for (std::uintptr_t a = rdata.lo; a + 24 <= rdata.hi; a += 4) {
        const auto* u = reinterpret_cast<const std::uint32_t*>(a);
        if (u[3] == td_rva && u[0] == 1 && u[1] == 0 &&
            u[5] == static_cast<std::uint32_t>(a - base)) {
            col = a;
            break;
        }
    }
    if (col == 0) return 0;
    for (std::uintptr_t a = rdata.lo; a + 16 <= rdata.hi; a += 8) {
        if (*reinterpret_cast<const std::uintptr_t*>(a) == col) return a + 8;
    }
    return 0;
}

// ---- state ------------------------------------------------------------------

struct Tracked {
    std::uintptr_t ptr;
    const UiClass* cls;
    const char* flow = nullptr;    // SelectionMenu only
};

struct Pending {
    bool open;
    std::uintptr_t ptr;
    const UiClass* cls;
    const char* which = nullptr;   // book events only: "main", "settings", ...
    const char* flow = nullptr;    // SelectionMenu opens only
    DWORD tid = 0;                 // queuing thread; 0 = any thread may flush
};

std::mutex g_mu;                  // guards g_open, g_pending
std::vector<Tracked> g_open;      // oldest first; a handful at most
std::vector<Pending> g_pending;   // events waiting for the outermost runner
// Set when g_pending gains an event: the outermost runner checks it for ANY
// component, because a UI controller is often activated inside a non-UI
// component's activation (a state's listeners), whose runner does not match.
std::atomic<bool> g_dirty{false};
// Bumped under g_mu when an event is queued or drained. A thread whose last
// flush saw this generation has nothing new to drain, so it skips the lock.
std::atomic<std::uint64_t> g_gen{1};
thread_local std::uint64_t t_seen_gen = 0;

// Caller holds g_mu.
inline void mark_dirty_locked() {
    g_dirty.store(true, std::memory_order_release);
    g_gen.fetch_add(1, std::memory_order_acq_rel);
}

// The BookMenu class entry (kind Root), set at arm time; null until then.
const UiClass* g_book_cls = nullptr;
// The quit-to-menu loading class: not in g_classes, so the runners never match
// it (a LevelGs has no UI vftable or +0x64 active bit).
UiClass g_quit_cls = {"oe::dt::LevelGs", "QuitLoading", UiKind::Loading, 0};
// The LevelGs whose quit-to-menu fade is open, or 0. Held outside g_open:
// prune_locked would drop it as "not active". Guarded by g_mu.
std::uintptr_t g_quit_ptr = 0;
std::uintptr_t g_quit_vft = 0;   // g_quit_ptr's vftable when it opened
constexpr std::size_t kLevelGsDoneOff = 0x30;   // set to 1 when DespawnUiOut's timer expires

// The SelectionMenu class entry; null until armed.
const UiClass* g_selection_cls = nullptr;
// Vftable of oCDtEntityCpntMagicalObjectsDrop (not a UI class); 0 = not found.
std::uintptr_t g_drop_vft = 0;

thread_local int t_depth = 0;     // runner nesting on this thread

// ---- part trace --------------------------------------------------------------
std::atomic<bool> g_trace_on{false};
std::mutex g_trace_mu;
UiTraces g_traces;
constexpr std::size_t kTraceCap = 8192;   // ~7 minutes of a busy kit at 20 Hz drains

// After a runner returns: queue a watched component's change of active bit.
// `activated`: the ACTIVATE runner ran on it. A one-shot part (an event
// state, an Fx, a sound) switches itself off again inside that same call, so
// its bit reads off before and after; it still ran, so it is queued as a
// pulse (on, then off, same stamp). Without this, hit effects, impacts and
// sounds never showed in a trace however often they played.
inline void trace_after(void* cpnt, bool activated) {
    if (!cpnt || !g_trace_on.load(std::memory_order_acquire)) return;
    const auto ptr = reinterpret_cast<std::uintptr_t>(cpnt);
    std::lock_guard<std::mutex> lk(g_trace_mu);
    g_traces.after(ptr, activated);
}
// Which flow is activating on this thread: "talent", "chest" or null.
thread_local const char* t_flow = nullptr;

struct FlowScope {
    const char* prev;
    explicit FlowScope(const char* flow) : prev(t_flow) { t_flow = flow; }
    ~FlowScope() { t_flow = prev; }
};

inline const UiClass* match(void* cpnt) {
    // Fault-guarded load of the vftable pointer.
    std::uintptr_t vft = 0;
    if (!cpnt || !mem_load(cpnt, &vft)) return nullptr;
    for (std::size_t i = 0; i < g_vft_count; ++i)
        if (g_vfts[i] == vft) return g_vft_class[i];
    return nullptr;
}

inline bool is_active(std::uintptr_t ptr) {
    std::uint8_t flags = 0;
    return mem_load(ptr + kFlagsOff, &flags) && (flags & kActiveBit) != 0;
}

// is_active() for a component that may be gone: the memory must still be
// readable and still carry the class's vftable, else it counts as not active.
inline bool is_active_checked(std::uintptr_t ptr, const UiClass* cls) {
    std::uintptr_t vft = 0;
    std::uint8_t flags = 0;
    return mem_load(ptr, &vft) && vft == cls->vft
        && mem_load(ptr + kFlagsOff, &flags) && (flags & kActiveBit) != 0;
}

// After a runner returns: compare the component's active bit with our record.
void record(void* cpnt, const UiClass* cls) {
    const auto ptr = reinterpret_cast<std::uintptr_t>(cpnt);
    // The original has returned; the component may have been freed meanwhile.
    const bool active = is_active_checked(ptr, cls);
    std::unique_lock<std::mutex> lk(g_mu);
    std::size_t i = 0;
    while (i < g_open.size() && g_open[i].ptr != ptr) ++i;
    const bool was = i < g_open.size();
    const DWORD tid = GetCurrentThreadId();
    if (active && !was) {
        const char* flow = nullptr;
        if (cls == g_selection_cls) flow = t_flow ? t_flow : "unknown";
        g_open.push_back({ptr, cls, flow});
        g_pending.push_back({true, ptr, cls, nullptr, flow, tid});
        mark_dirty_locked();
        if (flow) {
            // Rare event: log it outside the lock.
            lk.unlock();
            char buf[160];
            std::snprintf(buf, sizeof(buf),
                          "[ui-state] SelectionMenu open flow=%s ptr=0x%llx tid=%lu",
                          flow, static_cast<unsigned long long>(ptr),
                          static_cast<unsigned long>(tid));
            Loader::get().log(buf);
        }
    } else if (!active && was) {
        g_open.erase(g_open.begin() + static_cast<std::ptrdiff_t>(i));
        g_pending.push_back({false, ptr, cls, nullptr, nullptr, tid});
        mark_dirty_locked();
    }
}

std::string payload(const Pending& e) {
    char buf[288];
    if (e.which) {   // a book event: the controller is BookMenu, the kind is "book"
        std::snprintf(buf, sizeof(buf),
                      "{\"kind\":\"book\",\"class\":\"%s\",\"ptr\":%llu,\"which\":\"%s\"}",
                      e.cls->label, static_cast<unsigned long long>(e.ptr), e.which);
        return buf;
    }
    if (e.flow) {
        std::snprintf(buf, sizeof(buf),
                      "{\"kind\":\"%s\",\"class\":\"%s\",\"ptr\":%llu,\"flow\":\"%s\"}",
                      ui_kind_name(e.cls->kind), e.cls->label,
                      static_cast<unsigned long long>(e.ptr), e.flow);
        return buf;
    }
    std::snprintf(buf, sizeof(buf),
                  "{\"kind\":\"%s\",\"class\":\"%s\",\"ptr\":%llu}",
                  ui_kind_name(e.cls->kind), e.cls->label,
                  static_cast<unsigned long long>(e.ptr));
    return buf;
}

// Emit what the runners queued, once the outermost runner on this thread has
// returned: a mod handler never runs inside the engine's activation.
// Only this thread's events (and tid 0 = any thread) are drained: another
// thread's runner may be mid-activation. Events for one controller keep their
// queued order: an event waits while an earlier one for the same ptr is held
// for another thread, so a close never reaches mods before its open.
void flush() {
    const DWORD tid = GetCurrentThreadId();
    std::vector<Pending> out;
    std::size_t left = 0;
    DWORD other = 0;
    {
        std::lock_guard<std::mutex> lk(g_mu);
        left = rsmm::drain_in_order(g_pending, tid, out, other);
        g_dirty.store(!g_pending.empty(), std::memory_order_release);
        // Draining can unblock another thread's events: make it look again.
        if (!out.empty()) g_gen.fetch_add(1, std::memory_order_acq_rel);
        t_seen_gen = g_gen.load(std::memory_order_acquire);
    }
    // One line per distinct stranded state: runners fire many times a frame.
    thread_local std::size_t t_last_left = 0;
    thread_local DWORD t_last_other = 0;
    if (left == 0) {
        t_last_left = 0;
        t_last_other = 0;
    } else if (left != t_last_left || other != t_last_other) {
        t_last_left = left;
        t_last_other = other;
        char buf[120];
        std::snprintf(buf, sizeof(buf),
                      "[ui-state] flush on tid=%lu left %zu event(s) for tid=%lu",
                      static_cast<unsigned long>(tid), left, static_cast<unsigned long>(other));
        Loader::get().log(buf);
    }
    for (const auto& e : out) {
        const char* name = e.open ? "ui:open" : "ui:close";
        if (script_has_handler(name)) script_emit_event_json(name, payload(e));
    }
}

// After the outermost runner on this thread returns: flush if something was
// queued since this thread last looked.
inline void maybe_flush() {
    if (t_depth == 0 && g_dirty.load(std::memory_order_acquire) &&
        g_gen.load(std::memory_order_acquire) != t_seen_gen)
        flush();
}

void hook_activate(void* cpnt) {
    const UiClass* cls = cpnt ? match(cpnt) : nullptr;
    ++t_depth;
    if (g_drop_vft && cpnt && *reinterpret_cast<const std::uintptr_t*>(cpnt) == g_drop_vft) {
        FlowScope chest("chest");
        g_real_activate(cpnt);
    } else {
        g_real_activate(cpnt);
    }
    --t_depth;
    trace_after(cpnt, true);
    if (cls) record(cpnt, cls);
    maybe_flush();
}

// The talent pick activates its SelectionMenu inside this call (any phase).
void hook_skill_sel(void* hero_ctrl, std::int32_t phase) {
    FlowScope talent("talent");
    g_real_skill_sel(hero_ctrl, phase);
}

void hook_deactivate(void* cpnt) {
    const UiClass* cls = cpnt ? match(cpnt) : nullptr;
    ++t_depth;
    g_real_deactivate(cpnt);
    --t_depth;
    trace_after(cpnt, false);
    if (cls) record(cpnt, cls);
    maybe_flush();
}

// ---- the book's mode ---------------------------------------------------------

// A BookMenu the engine can be asked about: readable and carrying BookMenu's
// vftable. Checked before every GetMode call, which derefs the pointer itself.
bool bm_valid(std::uintptr_t bm) {
    if (!g_book_cls || !g_book_cls->vft || bm == 0) return false;
    std::uintptr_t vft = 0;
    return mem_readable(reinterpret_cast<const void*>(bm), kBmReadSize) &&
           mem_load(bm, &vft) && vft == g_book_cls->vft;
}

// 0..5 via BookMenu_GetMode (5 = unknown handler); -1 when bm is not a valid
// BookMenu or the symbol did not resolve.
int bm_mode(std::uintptr_t bm) {
    if (!bm_valid(bm)) return -1;
    auto fn = engine::BookMenu_GetMode();
    if (!fn) return -1;
    const int m = fn(reinterpret_cast<void*>(bm));
    return (m < 0 || m > 5) ? 5 : m;
}

// The tracked BookMenu, or 0. g_mu is held only for the copy.
std::uintptr_t tracked_bm() {
    std::lock_guard<std::mutex> lk(g_mu);
    for (const auto& t : g_open)
        if (t.cls == g_book_cls) return t.ptr;
    return 0;
}

// Detour on BookMenu_SetModeState(sm, new_state, a, b): sm = BM+0x68. Every
// book mode change comes through here; the mode is read before and after the
// original and a change queues ui:close (old book) / ui:open (new book).
void hook_set_mode(void* sm, void* st, void* a, void* b) {
    const std::uintptr_t bm = sm ? reinterpret_cast<std::uintptr_t>(sm) - kBmStateOff : 0;
    const bool ours = bm_valid(bm);
    const int before = ours ? bm_mode(bm) : -1;
    ++t_depth;
    g_real_set_mode(sm, st, a, b);
    --t_depth;
    if (ours) {
        const int after = bm_mode(bm);
        if (before != after) {
            const DWORD tid = GetCurrentThreadId();
            std::lock_guard<std::mutex> lk(g_mu);
            if (const char* w = ui_book_mode_name(before)) {
                g_pending.push_back({false, bm, g_book_cls, w, nullptr, tid});
                mark_dirty_locked();
            }
            if (const char* w = ui_book_mode_name(after)) {
                g_pending.push_back({true, bm, g_book_cls, w, nullptr, tid});
                mark_dirty_locked();
            }
        }
    }
    maybe_flush();
}

// ---- quit-to-menu loading ---------------------------------------------------

// Idempotent: queue the open unless `lg` is already open / the close if `lg`
// is open. A different LevelGs still open is stale (it went away without a
// DespawnUiOut expiry or a Leave): its close is queued before the new open.
void quit_open(std::uintptr_t lg, const char* why) {
    std::uintptr_t stale = 0;
    {
        std::lock_guard<std::mutex> lk(g_mu);
        if (g_quit_ptr == lg) return;
        stale = g_quit_ptr;
        if (stale != 0)
            g_pending.push_back({false, stale, &g_quit_cls, nullptr, nullptr, GetCurrentThreadId()});
        g_quit_ptr = lg;
        g_quit_vft = 0;
        mem_load(lg, &g_quit_vft);
        g_pending.push_back({true, lg, &g_quit_cls, nullptr, nullptr, GetCurrentThreadId()});
        mark_dirty_locked();
    }
    char buf[120];
    if (stale != 0) {
        std::snprintf(buf, sizeof(buf), "[ui-state] QuitLoading replaced stale 0x%llx",
                      static_cast<unsigned long long>(stale));
        Loader::get().log(buf);
    }
    std::snprintf(buf, sizeof(buf), "[ui-state] QuitLoading open (%s) tid=%lu", why,
                  static_cast<unsigned long>(GetCurrentThreadId()));
    Loader::get().log(buf);
}

void quit_close(std::uintptr_t lg, const char* why) {
    {
        std::lock_guard<std::mutex> lk(g_mu);
        if (g_quit_ptr == 0 || g_quit_ptr != lg) return;
        g_quit_ptr = 0;
        g_pending.push_back({false, lg, &g_quit_cls, nullptr, nullptr, GetCurrentThreadId()});
        mark_dirty_locked();
    }
    char buf[120];
    std::snprintf(buf, sizeof(buf), "[ui-state] QuitLoading close (%s) tid=%lu", why,
                  static_cast<unsigned long>(GetCurrentThreadId()));
    Loader::get().log(buf);
}

void hook_spawn_ui_out(void* lg, std::int32_t phase, float* dt) {
    ++t_depth;
    g_real_spawn_ui_out(lg, phase, dt);
    --t_depth;
    if (phase == 0 && lg) quit_open(reinterpret_cast<std::uintptr_t>(lg), "SpawnUiOut phase 0");
    maybe_flush();
}

void hook_despawn_ui_out(void* lg, std::int32_t phase, float* dt) {
    ++t_depth;
    g_real_despawn_ui_out(lg, phase, dt);
    --t_depth;
    if (phase == 2 && lg) {
        const auto p = reinterpret_cast<std::uintptr_t>(lg);
        std::uint8_t done = 0;
        bool mine;
        {
            std::lock_guard<std::mutex> lk(g_mu);
            mine = (g_quit_ptr == p);
        }
        if (mine && mem_load(p + kLevelGsDoneOff, &done) && done == 1)
            quit_close(p, "DespawnUiOut expiry");
    }
    maybe_flush();
}

// Fallback close; the pointer is only compared, never read.
void hook_level_leave(void* lg, void* arg) {
    ++t_depth;
    g_real_leave(lg, arg);
    --t_depth;
    if (lg) quit_close(reinterpret_cast<std::uintptr_t>(lg), "LevelGs leave");
    maybe_flush();
}

// Drop tracked controllers that are gone or no longer active (destroyed
// without a deactivate, or a missed transition). Each one queues its ui:close
// (tid 0: any thread may flush it), emitted by the next outermost runner: prune
// runs inside Lua calls that hold the script lock, so it must not flush here.
void prune_locked() {
    // The quit LevelGs is gone (unreadable or another vftable): its close was
    // missed, so close it here rather than leave loading open all run.
    if (g_quit_ptr != 0) {
        std::uintptr_t vft = 0;
        if (!mem_load(g_quit_ptr, &vft) || vft != g_quit_vft) {
            g_pending.push_back({false, g_quit_ptr, &g_quit_cls, nullptr, nullptr, 0});
            mark_dirty_locked();
            g_quit_ptr = 0;
        }
    }
    for (std::size_t i = 0; i < g_open.size();) {
        const Tracked t = g_open[i];
        if (is_active_checked(t.ptr, t.cls)) { ++i; continue; }
        g_open.erase(g_open.begin() + static_cast<std::ptrdiff_t>(i));
        g_pending.push_back({false, t.ptr, t.cls, nullptr, nullptr, 0});
        mark_dirty_locked();
    }
}

} // namespace

const char* ui_kind_name(UiKind kind) {
    switch (kind) {
        case UiKind::Menu: return "menu";
        case UiKind::Book: return "book";
        case UiKind::Modal: return "modal";
        case UiKind::Loading: return "loading";
        case UiKind::Page: return "page";
        case UiKind::Root: return "root";
        case UiKind::Cinematic: return "cinematic";
        default: return nullptr;
    }
}

const char* ui_book_mode_name(int mode) {
    switch (mode) {
        case 0: return "main";
        case 1: return "settings";
        case 2: return "score";
        case 3: return "credits";
        default: return nullptr;   // 4 closed, 5 unknown
    }
}

bool ui_kind_from_name(const char* name, UiKind* out) {
    if (!name) return false;
    for (int k = 0; k < static_cast<int>(UiKind::Count); ++k) {
        if (std::strcmp(name, ui_kind_name(static_cast<UiKind>(k))) == 0) {
            *out = static_cast<UiKind>(k);
            return true;
        }
    }
    return false;
}

bool ui_state_armed() { return g_armed.load(std::memory_order_acquire); }

void UiTraces::watch(lua_State* owner, std::uintptr_t ptr, bool active) {
    traces[owner].watch[ptr] = active;
}

void UiTraces::unwatch(lua_State* owner, std::uintptr_t ptr) {
    auto it = traces.find(owner);
    if (it != traces.end()) it->second.watch.erase(ptr);
}

bool UiTraces::watching() const {
    for (const auto& entry : traces) if (!entry.second.watch.empty()) return true;
    return false;
}

void UiTraces::after(std::uintptr_t ptr, bool activated) {
    bool sampled = false, active = false;
    std::uint64_t now = 0;
    for (auto& [owner, trace] : traces) {
        const auto it = trace.watch.find(ptr);
        if (it == trace.watch.end()) continue;
        // Read once so every watcher sees the same change and timestamp.
        if (!sampled) {
            std::uint8_t flags = 0;
            active = mem_load(ptr + kFlagsOff, &flags) && (flags & kActiveBit) != 0;
            now = GetTickCount64();
            sampled = true;
        }
        if (active == it->second) {
            if (!activated || active) continue;
            if (trace.buf.size() + 2 > kTraceCap) { trace.dropped += 2; continue; }
            trace.buf.push_back({ptr, true, now});
            trace.buf.push_back({ptr, false, now});
            continue;
        }
        it->second = active;
        if (trace.buf.size() >= kTraceCap) { ++trace.dropped; continue; }
        trace.buf.push_back({ptr, active, now});
    }
}

std::vector<UiTraceEvent> UiTraces::take(lua_State* owner, std::size_t* dropped) {
    std::vector<UiTraceEvent> out;
    auto it = traces.find(owner);
    if (dropped) *dropped = it == traces.end() ? 0 : it->second.dropped;
    if (it != traces.end()) {
        out.swap(it->second.buf);
        it->second.dropped = 0;
    }
    return out;
}

bool ui_trace_watch(lua_State* owner, std::uintptr_t ptr, std::string* why) {
    if (!ptr) { if (why) *why = "null component"; return false; }
    if (!ui_state_arm(why)) return false;
    std::uint8_t flags = 0;
    if (!mem_load(ptr + kFlagsOff, &flags)) { if (why) *why = "component not readable"; return false; }
    std::lock_guard<std::mutex> lk(g_trace_mu);
    g_traces.watch(owner, ptr, (flags & kActiveBit) != 0);
    g_trace_on.store(true, std::memory_order_release);
    return true;
}

void ui_trace_unwatch(lua_State* owner, std::uintptr_t ptr) {
    std::lock_guard<std::mutex> lk(g_trace_mu);
    g_traces.unwatch(owner, ptr);
    g_trace_on.store(g_traces.watching(), std::memory_order_release);
}

void ui_trace_clear(lua_State* owner) {
    std::lock_guard<std::mutex> lk(g_trace_mu);
    g_traces.clear(owner);
    g_trace_on.store(g_traces.watching(), std::memory_order_release);
}

std::vector<UiTraceEvent> ui_trace_take(lua_State* owner, std::size_t* dropped) {
    std::lock_guard<std::mutex> lk(g_trace_mu);
    return g_traces.take(owner, dropped);
}

bool ui_state_arm(std::string* why) {
    std::lock_guard<std::mutex> lk(g_arm_mu);
    if (g_armed.load()) return true;
    auto fail = [&](const std::string& reason, bool error) {
        g_arm_why = reason;
        if (why) *why = reason;
        if (error) Loader::get().log_err("[ui-state] " + reason);
        else Loader::get().log("[ui-state] " + reason);
        return false;
    };
    if (!g_arm_why.empty()) {            // a failed arm is not retried every call
        if (why) *why = g_arm_why;
        return false;
    }
    if (flag_enabled("RSMM_DISABLE_UI_STATE"))
        return fail("disabled by RSMM_DISABLE_UI_STATE", false);
    if (!fn_resolver_init()) return fail("fn_resolver_init failed", true);

    const auto base = reinterpret_cast<std::uintptr_t>(GetModuleHandleW(nullptr));
    Section rdata{}, data{};
    if (!image_sections(base, &rdata, &data))
        return fail("could not read the game's .rdata/.data sections", true);
    std::string found, missing;
    for (auto& c : g_classes) {
        c.vft = find_vftable(base, rdata, data, c.rtti);
        if (c.vft) {
            g_vfts[g_vft_count] = c.vft;
            g_vft_class[g_vft_count] = &c;
            ++g_vft_count;
            found += found.empty() ? c.label : std::string(",") + c.label;
        } else {
            missing += missing.empty() ? c.label : std::string(",") + c.label;
        }
    }
    if (g_vft_count == 0)
        return fail("no UI controller vftable found by RTTI (game patched?)", true);
    if (!missing.empty())
        Loader::get().log_warn("[ui-state] RTTI not found for: " + missing);

    std::uintptr_t act_va = 0, deact_va = 0;
    if (!hook_install("ui-state", "EntityComponent_RunActivate",
                      Sym::EntityComponent_RunActivate_Pattern,
                      reinterpret_cast<void*>(&hook_activate),
                      reinterpret_cast<void**>(&g_real_activate), &act_va))
        return fail("could not hook EntityComponent_RunActivate", true);
    if (!hook_install("ui-state", "EntityComponent_RunDeactivate",
                      Sym::EntityComponent_RunDeactivate_Pattern,
                      reinterpret_cast<void*>(&hook_deactivate),
                      reinterpret_cast<void**>(&g_real_deactivate), &deact_va)) {
        hook_remove(act_va);
        return fail("could not hook EntityComponent_RunDeactivate", true);
    }
    g_drop_vft = find_vftable(base, rdata, data, "oCDtEntityCpntMagicalObjectsDrop");
    if (!g_drop_vft)
        Loader::get().log_warn("[ui-state] MagicalObjectsDrop RTTI not found: chest flow unavailable");
    for (auto& c : g_classes) {
        if (c.vft && std::strcmp(c.label, "BookMenu") == 0) g_book_cls = &c;
        if (c.vft && std::strcmp(c.label, "SelectionMenu") == 0) g_selection_cls = &c;
    }
    if (!g_book_cls) {
        Loader::get().log_warn("[ui-state] BookMenu class not found: book events unavailable");
    } else if (!hook_install("ui-state", "BookMenu_SetModeState",
                             Sym::BookMenu_SetModeState_Pattern,
                             reinterpret_cast<void*>(&hook_set_mode),
                             reinterpret_cast<void**>(&g_real_set_mode))) {
        Loader::get().log_warn("[ui-state] could not hook BookMenu_SetModeState: "
                               "book ui:open/ui:close unavailable");
    }
    if (!hook_install("ui-state", "HeroController_SkillSelectionMenuState",
                      Sym::HeroController_SkillSelectionMenuState_Pattern,
                      reinterpret_cast<void*>(&hook_skill_sel),
                      reinterpret_cast<void**>(&g_real_skill_sel))) {
        Loader::get().log_warn("[ui-state] could not hook HeroController_SkillSelectionMenuState: "
                               "talent SelectionMenu flow reads \"unknown\"");
    }
    {
        std::uintptr_t spawn_va = 0, despawn_va = 0;
        if (!hook_install("ui-state", "LevelGs_StateSpawnUiOut",
                          Sym::LevelGs_StateSpawnUiOut_Pattern,
                          reinterpret_cast<void*>(&hook_spawn_ui_out),
                          reinterpret_cast<void**>(&g_real_spawn_ui_out), &spawn_va)) {
            Loader::get().log_warn("[ui-state] could not hook LevelGs_StateSpawnUiOut: "
                                   "quit-to-menu loading unavailable");
        } else if (!hook_install("ui-state", "LevelGs_StateDespawnUiOut",
                                 Sym::LevelGs_StateDespawnUiOut_Pattern,
                                 reinterpret_cast<void*>(&hook_despawn_ui_out),
                                 reinterpret_cast<void**>(&g_real_despawn_ui_out), &despawn_va)) {
            hook_remove(spawn_va);
            Loader::get().log_warn("[ui-state] could not hook LevelGs_StateDespawnUiOut: "
                                   "quit-to-menu loading unavailable");
        } else if (!hook_install("ui-state", "LevelGs_Leave",
                                 Sym::LevelGs_Leave_Pattern,
                                 reinterpret_cast<void*>(&hook_level_leave),
                                 reinterpret_cast<void**>(&g_real_leave))) {
            hook_remove(spawn_va);
            hook_remove(despawn_va);
            Loader::get().log_warn("[ui-state] could not hook LevelGs_Leave: "
                                   "quit-to-menu loading unavailable");
        }
    }
    g_armed.store(true, std::memory_order_release);
    Loader::get().log("[ui-state] armed: " + std::to_string(g_vft_count) + " UI classes (" +
                      found + ") -> R.ui, R.on('ui:open'/'ui:close')");
    return true;
}

bool install_ui_state_hooks() {
    // Armed at loader startup so controllers opened later are all seen and a
    // mod's first R.ui call already knows what is open. A refusal (disabled,
    // game patched) is logged by ui_state_arm and costs only this capability.
    return ui_state_arm();
}

int ui_state_book_mode() {
    if (!ui_state_armed()) return -1;
    return bm_mode(tracked_bm());
}

const char* ui_state_page() {
    if (!ui_state_armed()) return nullptr;
    const std::uintptr_t bm = tracked_bm();
    const int mode = bm_mode(bm);
    if (mode < 0 || mode > 3) return nullptr;
    std::uintptr_t cur = 0;
    if (!mem_load(bm + kBmPageOff, &cur) || cur == 0) return nullptr;
    int depth = 0;
    for (; depth < kMaxChildDepth; ++depth) {
        std::uintptr_t next = 0;
        if (!mem_load(cur + kPageChildOff, &next) || next == 0) break;
        cur = next;
    }
    std::uintptr_t vft = 0;
    if (!mem_load(cur, &vft)) return nullptr;
    const UiClass* cls = nullptr;
    for (std::size_t i = 0; i < g_vft_count; ++i)
        if (g_vfts[i] == vft && g_vft_class[i]->kind == UiKind::Page) cls = g_vft_class[i];
    if (!cls) return nullptr;
    // Credits is the credits book itself (mode 3), or a TutoCompendium page
    // opened as a child of another page (under Settings); the Tuto TAB is a
    // top-level page (depth 0) of the same class.
    if (mode == 3) return "CreditsPage";
    if (depth >= 1 && std::strcmp(cls->rtti, "oe::dt::TutoCompendiumPageEntityCpnt") == 0)
        return "CreditsPage";
    return cls->label;
}

int ui_state_count(UiKind kind) {
    if (!ui_state_armed()) return -1;
    if (kind == UiKind::Book) {
        // No BookMenu yet (early boot, before it activates): no book is shown.
        const std::uintptr_t bm = tracked_bm();
        if (bm == 0) return 0;
        const int m = bm_mode(bm);
        // Unreadable mode (GetMode unresolved) or an unknown handler (5): the
        // book's visibility is unknown, which is not "closed". Only 4 is.
        if (m < 0 || m == 5) return kUiCountUnknown;
        return (m == 4) ? 0 : 1;
    }
    std::lock_guard<std::mutex> lk(g_mu);
    prune_locked();
    int n = 0;
    for (const auto& t : g_open)
        if (t.cls->kind == kind) ++n;
    if (kind == UiKind::Loading && g_quit_ptr != 0) ++n;
    return n;
}

std::vector<UiOpen> ui_state_open() {
    std::vector<UiOpen> out;
    if (!ui_state_armed()) return out;
    std::lock_guard<std::mutex> lk(g_mu);
    prune_locked();
    for (const auto& t : g_open) out.push_back({t.ptr, t.cls->kind, t.cls->label, t.flow});
    if (g_quit_ptr != 0) out.push_back({g_quit_ptr, g_quit_cls.kind, g_quit_cls.label, nullptr});
    return out;
}

} // namespace rsmm
