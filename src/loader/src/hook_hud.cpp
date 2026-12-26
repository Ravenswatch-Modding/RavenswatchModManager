// R.ui.hud: mod-made gauges on the in-run HUD. Detours GameUiCpnt_UpdateAll, finds the
// oCGameUiDesktop, and parents an oCUIGauge (UiGauge_New) and an oCUILabel to its main layer.
// Offsets and helpers are the ones proven by the HUD probe (seen in game on build e04d).

#include "hook_hud.h"

#include <windows.h>

#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <utility>
#include <vector>

#include "fn_resolver.h"
#include "hook_menu_common.h"
#include "hook_util.h"
#include "loader.h"
#include "mem_safe.h"
#include "symbols.gen.h"
#include "symbols_api.gen.h"

namespace rsmm {
namespace {

using W = std::uintptr_t;
constexpr W kNone = ~W(0);
constexpr W kRoot = 0x88, kWinParent = 0x298, kFirstChild = 0x2a8, kNext = 0x08;
constexpr W kDeskMain = 0x310;
constexpr W kWinColor = 0x1d8, kWinFont = 0x1f8, kLabelScale = 0x310;
constexpr W kWinX = 0x2c8, kWinY = 0x2cc;
constexpr W kWinBaseX = 0x2b8, kWinBaseY = 0x2bc;
constexpr W kLabelSetTextSlot = 0x60;
constexpr W kWinName = 0x280;  // oCString, seen in game 2026-12-10 (HUD dump)
// oCUIGauge (oCUIGaugeDesc::vf16): fill, delayed fill, 3 textures, 3 RGBA tints, mode, clip.
constexpr W kGaugeFill = 0x310, kGaugeDelayed = 0x314, kGaugeTex = 0x318, kGaugeTint = 0x330;
constexpr W kGaugeMode = 0x360, kGaugeClip = 0x364, kPictureTex = 0x320;
constexpr W kTexRefs = 0x08;  // i64 ref count, bumped with LOCK by the desc's vf16
constexpr ULONGLONG kStaleMs = 250;
constexpr std::size_t kTextMax = 96;

using UpdateAll_t = void (*)(void*, void*);
UpdateAll_t g_real = nullptr;
W g_desktop_vft = 0, g_label_vft = 0, g_gauge_vft = 0, g_picture_vft = 0;
using GaugeNew_t = void* (*)();
GaugeNew_t g_gauge_new = nullptr;
engine::UiLabel_New_fn g_label_new = nullptr;
engine::UiWindow_AddChild_fn g_add_child = nullptr;
engine::UiWindow_SetSize_fn g_set_size = nullptr;
engine::UiWindow_SetFont_fn g_set_font = nullptr;
engine::GameUi_SetVisible_fn g_set_visible = nullptr;
W g_img_base = 0, g_img_size = 0;

bool g_installed = false;
constexpr const char* kNotYet = "not installed";
std::string g_why = kNotYet;

template <class T>
T rd(W base, W off, T dflt = T{}) {
    T v{};
    return mem_load(base + off, &v) ? v : dflt;
}
template <class T>
bool st(W base, W off, T v) {
    void* at = reinterpret_cast<void*>(base + off);
    if (!mem_writable(at, sizeof(T))) return false;
    std::memcpy(at, &v, sizeof(T));
    return true;
}
void* vp(W w) { return reinterpret_cast<void*>(w); }

std::string hex(std::uint64_t v) {
    char b[24];
    std::snprintf(b, sizeof b, "0x%llx", static_cast<unsigned long long>(v));
    return b;
}

// --- RTTI vftable lookup (copied from hook_ui_state.cpp) -----------------------

struct Section { W lo, hi; };

bool image_sections(W base, Section* rdata, Section* data) {
    auto* dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return false;
    auto* nt = reinterpret_cast<const IMAGE_NT_HEADERS64*>(base + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE) return false;
    auto* sec = IMAGE_FIRST_SECTION(nt);
    bool got_r = false, got_d = false;
    for (unsigned i = 0; i < nt->FileHeader.NumberOfSections; ++i) {
        char name[9] = {};
        std::memcpy(name, sec[i].Name, 8);
        Section s{base + sec[i].VirtualAddress, base + sec[i].VirtualAddress + sec[i].Misc.VirtualSize};
        if (std::strcmp(name, ".rdata") == 0) { *rdata = s; got_r = true; }
        if (std::strcmp(name, ".data") == 0)  { *data = s;  got_d = true; }
    }
    return got_r && got_d;
}

W find_bytes(const Section& s, const char* needle, std::size_t n) {
    if (s.hi - s.lo < n) return 0;
    const auto* p = reinterpret_cast<const char*>(s.lo);
    const auto* end = reinterpret_cast<const char*>(s.hi) - n;
    for (; p <= end; ++p)
        if (*p == needle[0] && std::memcmp(p, needle, n) == 0) return reinterpret_cast<W>(p);
    return 0;
}

// Flat class names only (no namespaces): ".?AV<name>@@".
W find_vftable(W base, const Section& rdata, const Section& data, const std::string& cls) {
    const std::string name = ".?AV" + cls + "@@";
    const W str = find_bytes(data, name.c_str(), name.size() + 1);
    if (!str) return 0;
    const std::uint32_t td_rva = static_cast<std::uint32_t>(str - 0x10 - base);
    W col = 0;
    for (W a = rdata.lo; a + 24 <= rdata.hi; a += 4) {
        const auto* u = reinterpret_cast<const std::uint32_t*>(a);
        if (u[3] == td_rva && u[0] == 1 && u[1] == 0 && u[5] == static_cast<std::uint32_t>(a - base)) {
            col = a;
            break;
        }
    }
    if (!col) return 0;
    for (W a = rdata.lo; a + 16 <= rdata.hi; a += 8)
        if (*reinterpret_cast<const W*>(a) == col) return a + 8;
    return 0;
}

// --- widget helpers (from the probe) -------------------------------------------

std::string ocstr(W at) {
    menu::OcStr s{};
    if (!mem_load(at, &s) || !s.p) return "";
    char b[96] = {};
    const std::size_t n = std::min<std::size_t>(s.len & 0x7fffffffu, sizeof b - 1);
    if (!mem_copy_from(b, reinterpret_cast<W>(s.p), n)) return "<bad>";
    return std::string(b, n);
}

bool label_set_text(W label, const menu::OcStr* text) {
    W vt = 0, fn = 0;
    if (!mem_load(label, &vt) || vt < g_img_base || vt >= g_img_base + g_img_size
        || !mem_load(vt + kLabelSetTextSlot, &fn) || fn < g_img_base || fn >= g_img_base + g_img_size)
        return false;
    reinterpret_cast<void (*)(void*, const menu::OcStr*)>(fn)(vp(label), text);
    return true;
}

bool is_direct_child(W layer, W w) {
    W c = rd<W>(layer, kFirstChild);
    for (int n = 0; c && c != kNone && n < 400; ++n) {
        if (c == w) return true;
        if (!mem_load(c + kNext, &c)) return false;
    }
    return false;
}

// Depth-first over the main layer's subtree for an oCUILabel that has a font.
W find_font_source(W layer) {
    std::vector<W> stack{layer};
    for (int n = 0; !stack.empty() && n < 2000; ++n) {
        const W w = stack.back();
        stack.pop_back();
        if (w != layer && rd<W>(w, 0) == g_label_vft && rd<W>(w, kWinFont)) return w;
        W c = rd<W>(w, kFirstChild);
        for (int k = 0; c && c != kNone && k < 400; ++k) {
            stack.push_back(c);
            if (!mem_load(c + kNext, &c)) break;
        }
    }
    return 0;
}

// Depth-first from root for a widget with vftable vft and a non-null pointer at off.
W find_widget(W root, W vft, W off) {
    std::vector<W> stack{root};
    for (int n = 0; !stack.empty() && n < 4000; ++n) {
        const W w = stack.back();
        stack.pop_back();
        if (w != root && rd<W>(w, 0) == vft && rd<W>(w, off)) return w;
        W c = rd<W>(w, kFirstChild);
        for (int k = 0; c && c != kNone && k < 400; ++k) {
            stack.push_back(c);
            if (!mem_load(c + kNext, &c)) break;
        }
    }
    return 0;
}

// Same hand-off as oCUIGaugeDesc::vf16: the new gauge holds one more reference.
void gauge_take_texture(W gauge, int slot, W tex) {
    if (!tex) return;
    InterlockedIncrement64(reinterpret_cast<volatile LONG64*>(tex + kTexRefs));
    st(gauge, kGaugeTex + W(slot) * 8, tex);
}

// --- gauge table ---------------------------------------------------------------

// Label text storage: the label may keep the literal pointer, so buffers must outlive it.
// Two per gauge, alternated; retired (never freed) when the gauge is removed.
struct TextBufs {
    char b[2][kTextMax];
};

struct Live {
    W gauge = 0, label = 0, desktop = 0, label_parent = 0;
    bool borrowed = false;       // the gauge is the game's own (widget mode): never hide it
    int applied_vis = -1;        // last visibility sent to the gauge (-1 unknown)
    int label_vis = -1;
    bool shown_has = false;      // label text was set
    std::string shown_text;
    unsigned buf_idx = 0;
    bool font_warned = false;
};

struct Rec {
    // requested state (the only part natives touch)
    int x = 0, y = 0, w = 0, h = 0;
    float r = 1, g = 1, b = 1, a = 1;
    std::string widget;          // name of a game gauge to drive instead of building one
    bool own_color = true;       // false: keep the game gauge's tints
    float fill = 0;
    bool has_text = false;
    std::string text;
    bool visible = true;
    bool removed = false;
    // live widgets (detour only)
    Live live;
    std::shared_ptr<TextBufs> bufs = std::make_shared<TextBufs>();
};

std::mutex g_mu;
std::map<int, Rec> g_gauges;
std::vector<std::shared_ptr<TextBufs>> g_retired;
int g_next_id = 1;

std::atomic<ULONGLONG> g_last_update{0};
W g_nosrc_desktop = 0;

// The game's own oCUIGauge named `name` (window name at +0x280), or 0.
W find_named_gauge(W root, const std::string& name) {
    std::vector<W> stack{root};
    for (int n = 0; !stack.empty() && n < 4000; ++n) {
        const W w = stack.back();
        stack.pop_back();
        if (w != root && rd<W>(w, 0) == g_gauge_vft && ocstr(w + kWinName) == name) return w;
        W c = rd<W>(w, kFirstChild);
        for (int k = 0; c && c != kNone && k < 400; ++k) {
            stack.push_back(c);
            if (!mem_load(c + kNext, &c)) break;
        }
    }
    return 0;
}

bool attach_gauge(Rec& rec, W desktop) {
    const W g = find_named_gauge(desktop, rec.widget);
    if (!g) return false;
    rec.live = Live{};
    rec.live.gauge = g;
    rec.live.desktop = desktop;
    rec.live.borrowed = true;
    Loader::get().log("[ui-hud] driving game gauge '" + rec.widget + "' " + hex(g));
    return true;
}

bool build_gauge(Rec& rec, W desktop, W layer) {
    auto& L = Loader::get();
    W tex[3] = {};
    const W src = find_widget(desktop, g_gauge_vft, kGaugeTex);
    if (src) {
        for (int i = 0; i < 3; ++i) tex[i] = rd<W>(src, kGaugeTex + W(i) * 8);
    } else if (const W pic = find_widget(desktop, g_picture_vft, kPictureTex)) {
        tex[0] = tex[1] = tex[2] = rd<W>(pic, kPictureTex);
    }
    if (!tex[0] && !tex[2]) {
        if (g_nosrc_desktop != desktop) {
            g_nosrc_desktop = desktop;
            L.log("[ui-hud] no gauge or picture texture under desktop " + hex(desktop) + ", retrying");
        }
        return false;
    }
    const W g = reinterpret_cast<W>(g_gauge_new());
    if (!g || rd<W>(g, 0) != g_gauge_vft) {
        L.log_err("[ui-hud] UiGauge_New returned " + hex(g) + " vft " + hex(rd<W>(g, 0)) + ", want "
                  + hex(g_gauge_vft));
        g_gauge_new = nullptr;  // never call it again this session
        g_why = "UiGauge_New returned an unexpected object";
        return false;
    }
    for (int i = 0; i < 3; ++i) gauge_take_texture(g, i, tex[i]);
    if (src) st(g, kGaugeMode, rd<std::int32_t>(src, kGaugeMode));
    st(g, kGaugeClip, std::uint8_t(1));
    g_add_child(vp(layer), vp(g));
    g_set_size(vp(g), rec.w, rec.h);
    st(g, kWinX, std::int32_t(rec.x)); st(g, kWinY, std::int32_t(rec.y));
    st(g, kWinBaseX, std::int32_t(rec.x)); st(g, kWinBaseY, std::int32_t(rec.y));
    g_set_visible(vp(g), rec.visible, false);
    rec.live = Live{};
    rec.live.gauge = g;
    rec.live.desktop = desktop;
    rec.live.applied_vis = rec.visible ? 1 : 0;
    L.log("[ui-hud] built gauge " + hex(g) + " from " + (src ? "gauge " + hex(src) : std::string("picture"))
          + " rect " + std::to_string(rec.x) + "," + std::to_string(rec.y) + " "
          + std::to_string(rec.w) + "x" + std::to_string(rec.h));
    return true;
}

bool build_label(Rec& rec, W layer, W parent) {
    auto& L = Loader::get();
    const W src = find_font_source(layer);
    if (!src) {
        if (!rec.live.font_warned) {
            rec.live.font_warned = true;
            L.log("[ui-hud] no font source under main layer " + hex(layer) + ", retrying");
        }
        return false;
    }
    const W label = reinterpret_cast<W>(g_label_new());
    if (!label) return false;
    g_set_font(vp(label), vp(src + kWinFont));
    float rgba[4];
    if (mem_copy_from(rgba, src + kWinColor, sizeof rgba)) mem_copy_to(label + kWinColor, rgba, sizeof rgba);
    const float scale = rd<float>(src, kLabelScale, 1.0f);
    if (scale > 0.1f && scale < 10.0f) st(label, kLabelScale, scale);
    // Own gauge: beside it on the main layer. Game gauge: at 0,0 in the gauge's parent.
    // A label on its own (w == 0, R.ui.hud.gauge{ bar = false }): at x,y, in its own colour.
    const bool alone = !rec.live.borrowed && rec.w == 0;
    if (alone && rec.own_color) {
        const float c[4] = {rec.r, rec.g, rec.b, rec.a};
        mem_copy_to(label + kWinColor, c, sizeof c);
    }
    const int lx = rec.live.borrowed ? 0 : alone ? rec.x : rec.x + rec.w + 8;
    const int ly = rec.live.borrowed ? 0 : rec.y;
    const int lh = rec.h > 24 ? rec.h : 24;
    g_add_child(vp(parent), vp(label));
    g_set_size(vp(label), 400, lh);
    st(label, kWinX, std::int32_t(lx)); st(label, kWinY, std::int32_t(ly));
    st(label, kWinBaseX, std::int32_t(lx)); st(label, kWinBaseY, std::int32_t(ly));
    g_set_visible(vp(label), false, false);
    if (alone) L.log("[ui-hud] built label " + hex(label) + " at " + std::to_string(lx) + "," + std::to_string(ly));
    rec.live.label = label;
    rec.live.label_parent = parent;
    rec.live.label_vis = 0;
    rec.live.shown_has = false;
    rec.live.shown_text.clear();
    return true;
}

void hide_live(Live& lv) {
    if (lv.gauge && !lv.borrowed && rd<W>(lv.gauge, 0) == g_gauge_vft && lv.applied_vis != 0) {
        g_set_visible(vp(lv.gauge), false, false);
        lv.applied_vis = 0;
    }
    if (lv.label && rd<W>(lv.label, 0) == g_label_vft && lv.label_vis != 0) {
        g_set_visible(vp(lv.label), false, false);
        lv.label_vis = 0;
    }
}

void apply_bar(Rec& rec, Live& lv) {
    const float fill = rec.fill;
    st(lv.gauge, kGaugeFill, fill);
    st(lv.gauge, kGaugeDelayed, fill);
    if (rec.own_color) {
        // Seen in game 2026-12-10: slot 1 paints the filled part, slot 0 the empty track.
        const float tints[3][4] = {{0.0f, 0.0f, 0.0f, 0.6f},
                                   {rec.r, rec.g, rec.b, rec.a},
                                   {rec.r, rec.g, rec.b, rec.a * 0.5f}};
        mem_copy_to(lv.gauge + kGaugeTint, tints, sizeof tints);
    }
    // A game gauge keeps the game's visibility until the mod hides it.
    const int want = rec.visible ? 1 : 0;
    if (lv.borrowed && lv.applied_vis == -1 && rec.visible) lv.applied_vis = 1;
    if (lv.applied_vis != want) {
        g_set_visible(vp(lv.gauge), rec.visible, false);
        lv.applied_vis = want;
    }
}

void apply_rec(Rec& rec, W desktop, W layer) {
    Live& lv = rec.live;
    if (rec.removed) {
        // shortcut: removed widgets stay parented and hidden until the desktop goes away; detach and destroy once UiWindow_RemoveChild/UiWindow_Destroy are proven safe on gauges.
        hide_live(lv);
        return;
    }
    if (rec.widget.empty() && rec.w == 0) {
        // a label on its own: no bar
    } else if (!rec.widget.empty()) {
        if (!lv.gauge || lv.desktop != desktop || rd<W>(lv.gauge, 0) != g_gauge_vft
            || ocstr(lv.gauge + kWinName) != rec.widget) {
            if (!attach_gauge(rec, desktop)) return;
        }
    } else if (!lv.gauge || lv.desktop != desktop || !is_direct_child(layer, lv.gauge)) {
        if (!g_gauge_new || !build_gauge(rec, desktop, layer)) return;
    }
    if (lv.gauge) apply_bar(rec, lv);

    if (rec.has_text) {
        const W parent = lv.borrowed ? rd<W>(lv.gauge, kWinParent) : layer;
        if (!parent) return;
        if (!lv.label || lv.label_parent != parent || !is_direct_child(parent, lv.label)) {
            lv.label = 0;
            if (!build_label(rec, layer, parent)) return;
        }
        if (!lv.shown_has || lv.shown_text != rec.text) {
            char* b = rec.bufs->b[lv.buf_idx++ & 1];
            const std::size_t n = rec.text.size() < kTextMax - 1 ? rec.text.size() : kTextMax - 1;
            std::memcpy(b, rec.text.data(), n);
            b[n] = 0;
            menu::OcStr t{b, std::uint32_t(n) | menu::kLiteral, 0};
            if (label_set_text(lv.label, &t)) {
                lv.shown_has = true;
                lv.shown_text = rec.text;
            }
        }
    }
    const int lwant = (rec.has_text && rec.visible) ? 1 : 0;
    if (lv.label && lv.label_vis != lwant) {
        g_set_visible(vp(lv.label), lwant != 0, false);
        lv.label_vis = lwant;
    }
}

void apply_all(W desktop, W layer) {
    std::vector<std::pair<int, Rec>> snap;
    {
        std::lock_guard<std::mutex> lk(g_mu);
        for (auto& kv : g_gauges) snap.emplace_back(kv.first, kv.second);
    }
    for (auto& [id, rec] : snap) {
        apply_rec(rec, desktop, layer);
        std::lock_guard<std::mutex> lk(g_mu);
        auto it = g_gauges.find(id);
        if (it == g_gauges.end()) {
            hide_live(rec.live);  // erased while we worked
            continue;
        }
        it->second.live = rec.live;
        if (it->second.removed) {
            hide_live(it->second.live);
            g_retired.push_back(it->second.bufs);
            g_gauges.erase(it);
        }
    }
}

void on_update_all(void* list) {
    std::uint32_t count = 0;
    W arr = 0, comp = 0, root = 0;
    if (!mem_load(reinterpret_cast<W>(list), &count) || count == 0
        || !mem_load(reinterpret_cast<W>(list) + 8, &arr) || !arr
        || !mem_load(arr, &comp) || !comp || !mem_load(comp + kRoot, &root) || !root)
        return;
    // The desktop is an ancestor of the component's window: walk parents.
    W desktop = 0;
    int guard = 0;
    for (W w = root; w && w != kNone && guard < 64; w = rd<W>(w, kWinParent), ++guard) {
        if (rd<W>(w, 0) == g_desktop_vft) { desktop = w; break; }
    }
    if (!desktop) return;
    const W layer = rd<W>(desktop, kDeskMain);
    if (!layer) return;
    g_last_update.store(GetTickCount64(), std::memory_order_relaxed);
    apply_all(desktop, layer);
}

void hook_update_all(void* unused, void* list) {
    g_real(unused, list);
    on_update_all(list);
}

} // namespace

bool install_hud_hooks() {
    auto& L = Loader::get();
    if (flag_enabled("RSMM_DISABLE_UI_HUD")) {
        g_why = "disabled by RSMM_DISABLE_UI_HUD";
        L.log("[ui-hud] off (RSMM_DISABLE_UI_HUD is set)");
        return false;
    }
    if (!fn_resolver_init()) {
        g_why = "fn_resolver_init failed";
        L.log_err("[ui-hud] fn_resolver_init failed");
        return false;
    }
    const W base = reinterpret_cast<W>(GetModuleHandleW(nullptr));
    Section rdata{}, data{};
    std::uint32_t pe = 0, img = 0;
    if (!image_sections(base, &rdata, &data) || !mem_load(base + 0x3c, &pe)
        || !mem_load(base + pe + 24 + 56, &img)) {
        g_why = "image sections not readable";
        L.log_err("[ui-hud] image sections not readable");
        return false;
    }
    g_img_base = base;
    g_img_size = img;
    g_desktop_vft = find_vftable(base, rdata, data, "oCGameUiDesktop");
    g_label_vft = find_vftable(base, rdata, data, "oCUILabel");
    g_gauge_vft = find_vftable(base, rdata, data, "oCUIGauge");
    g_picture_vft = find_vftable(base, rdata, data, "oCUIPicture");
    if (g_gauge_vft) resolve_checked("ui-hud", "UiGauge_New", Sym::UiGauge_New_Pattern, &g_gauge_new);
    g_label_new = engine::UiLabel_New();
    g_add_child = engine::UiWindow_AddChild();
    g_set_size = engine::UiWindow_SetSize();
    g_set_font = engine::UiWindow_SetFont();
    g_set_visible = engine::GameUi_SetVisible();
    if (!g_desktop_vft || !g_label_vft || !g_gauge_vft || !g_gauge_new || !g_label_new || !g_add_child
        || !g_set_size || !g_set_font || !g_set_visible) {
        g_why = "a HUD class or call target did not resolve";
        L.log_err("[ui-hud] unresolved: vft desktop/label/gauge " + hex(g_desktop_vft) + "/" + hex(g_label_vft)
                  + "/" + hex(g_gauge_vft));
        return false;
    }
    if (!hook_install("ui-hud", "GameUiCpnt_UpdateAll", Sym::GameUiCpnt_UpdateAll_Pattern,
                      reinterpret_cast<void*>(&hook_update_all), reinterpret_cast<void**>(&g_real))) {
        g_why = "GameUiCpnt_UpdateAll hook failed";
        return false;
    }
    g_installed = true;
    g_why.clear();
    L.log("[ui-hud] armed");
    return true;
}

bool hud_available(std::string* why) {
    if (g_installed && g_gauge_new) return true;
    if (why) *why = g_why.empty() ? std::string("HUD gauges unavailable") : g_why;
    return false;
}

int hud_gauge_new(int x, int y, int w, int h, float r, float g, float b, float a,
                  const std::string* widget, std::string* why) {
    // Mods' init.lua runs before the hooks arm (seen 2026-12-12: init 2 s
    // ahead of "[ui-hud] armed"); its gauges and labels wait for them. Only a
    // HUD that failed or was switched off refuses.
    const bool pending = !g_installed && g_why == kNotYet;
    if (pending && flag_enabled("RSMM_DISABLE_UI_HUD")) {
        if (why) *why = "disabled by RSMM_DISABLE_UI_HUD";
        return 0;
    }
    if (!pending && !hud_available(why)) return 0;
    if (!widget && !(w == 0 && h == 0) && (w <= 0 || h <= 0)) {
        if (why) *why = "w and h must be greater than 0 (both 0: text alone)";
        return 0;
    }
    std::lock_guard<std::mutex> lk(g_mu);
    const int id = g_next_id++;
    Rec& rec = g_gauges[id];
    rec.x = x; rec.y = y; rec.w = w; rec.h = h;
    rec.r = r; rec.g = g; rec.b = b; rec.a = a;
    if (widget) rec.widget = *widget;
    rec.own_color = a >= 0.0f;  // widget mode passes a < 0 to keep the game's tints
    return id;
}

void hud_gauge_set(int id, float fill, const std::string* text) {
    if (!(fill > 0.0f)) fill = 0.0f;  // also catches NaN
    if (fill > 1.0f) fill = 1.0f;
    std::lock_guard<std::mutex> lk(g_mu);
    auto it = g_gauges.find(id);
    if (it == g_gauges.end() || it->second.removed) return;
    it->second.fill = fill;
    it->second.has_text = text != nullptr;
    if (text) it->second.text = *text;
}

void hud_gauge_visible(int id, bool visible) {
    std::lock_guard<std::mutex> lk(g_mu);
    auto it = g_gauges.find(id);
    if (it == g_gauges.end() || it->second.removed) return;
    it->second.visible = visible;
}

void hud_gauge_remove(int id) {
    std::lock_guard<std::mutex> lk(g_mu);
    auto it = g_gauges.find(id);
    if (it == g_gauges.end()) return;
    // The detour hides the widgets and drops the record on its next run.
    it->second.removed = true;
}

void hud_on_main_poll() {
    if (!g_installed) return;
    const ULONGLONG last = g_last_update.load(std::memory_order_relaxed);
    if (last == 0 || GetTickCount64() - last < kStaleMs) return;
    static bool hidden = false;
    static ULONGLONG hidden_for = 0;
    if (hidden && hidden_for == last) return;
    hidden = true;
    hidden_for = last;
    std::lock_guard<std::mutex> lk(g_mu);
    for (auto& kv : g_gauges) hide_live(kv.second.live);
}

} // namespace rsmm
