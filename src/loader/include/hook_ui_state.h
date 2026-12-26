#pragma once
#include <cstdint>
#include <string>
#include <unordered_map>
#include <vector>

struct lua_State;

namespace rsmm {

// What the game's UI is showing (R.ui, PR #110).
//
// Every UI controller is an entity component, and every component is shown
// and hidden by the engine's two component runners: EntityComponent_RunActivate
// (calls vftable slot 28 = UiController_OnShow) and EntityComponent_RunDeactivate
// (slot 29 = OnHide). Both are detoured. They run for EVERY component in the
// game (states, timers, effects), so the detour rejects anything whose vftable
// is not one of the UI controller classes below before doing any other work.
//
// Open/closed is the component's own active bit (flags byte +0x64, bit 0x08),
// read after the original returns and compared with our record. The runners
// recurse through each other (a pending deactivate inside an activate), so
// counting calls would drift; reading the bit cannot.
//
// The classes are found by RTTI NAME at arm time (type descriptor -> complete
// object locator -> vftable), not by address, so a game patch that moves the
// vtables does not need a new symbol. A class whose RTTI is missing is skipped
// and logged; none found = not armed.
//
// Armed at loader startup (install_ui_state_hooks), so controllers that open
// before any mod asks are still tracked. The per-component cost is one vftable
// compare against ~31 entries. RSMM_DISABLE_UI_STATE=1 refuses to arm.

// Page = a page of the 3D book (hero selection, hero page, compendium tabs,
// tutorial, challenges, options, ...): one controller per page, so which one is
// active says where in the book the player is.
// Root = session-long controllers (MainMenu, BookMenu) active from boot to
// shutdown; NOT a visibility signal. Book = BookMenu's mode state machine
// (BM+0x68): the book is shown when its mode is main-menu / Settings / score /
// credits, not when closed. No controller class maps to Book; it is read from
// the mode (BookMenu_GetMode) and its changes come from a detour on
// BookMenu_SetModeState, which emits ui:open / ui:close kind "book" with a
// `which` ("main", "settings", "score", "credits").
// Loading also covers QuitLoading, the quit-to-menu fade: no UI controller
// activates then, so it is derived from the LevelGs state machine (detours on
// LevelGs_StateSpawnUiOut / StateDespawnUiOut / Leave) and held apart from the
// tracked controllers.
// Cinematic = the in-game cutscene controller (CinematicUiController).
enum class UiKind : int { Menu = 0, Book = 1, Modal = 2, Loading = 3, Page = 4, Root = 5,
                          Cinematic = 6, Count = 7 };

// Install the runner detours (idempotent). False + why when not armed.
bool ui_state_arm(std::string* why = nullptr);
// Loader-init entry point (dllmain's install_guarded list): ui_state_arm().
bool install_ui_state_hooks();
bool ui_state_armed();

// How many controllers of `kind` are open now; -1 when not armed. Book is 1
// when the book's mode is 0..3 and 0 only for mode 4 (closed) or no BookMenu
// yet; it is -2 (kUiCountUnknown) when the mode cannot be read
// (BookMenu_GetMode unresolved) or the handler is unknown (mode 5), so an
// unknown book is never reported as closed. Prunes any
// tracked controller whose memory is gone or that is no longer active, so a
// controller destroyed without a deactivate cannot leave a kind stuck open.
constexpr int kUiCountUnknown = -2;
int ui_state_count(UiKind kind);

struct UiOpen {
    std::uintptr_t ptr;
    UiKind kind;
    const char* label;   // "EscapeGameMenu", "Modal", ... (static storage)
    const char* flow;    // SelectionMenu only: "talent", "chest" or "unknown"; else nullptr
};
// Every open controller, oldest first.
std::vector<UiOpen> ui_state_open();

// The book's mode (BookMenu_GetMode): 0 main-menu book, 1 Settings from pause,
// 2 Score, 3 Credits, 4 closed, 5 unknown handler. -1 when not armed, or no
// BookMenu is tracked, or the symbol is unresolved. Safe from any thread: the
// BookMenu pointer is checked (readable, vftable) before the engine call.
int ui_state_book_mode();
// "main" / "settings" / "score" / "credits" for modes 0..3, else nullptr.
const char* ui_book_mode_name(int mode);

// The book page being shown: BookMenu's current page (BM+0x1e0) followed down
// its child chain (+0xd8) to the leaf, mapped to a Page-kind label. Static
// string, or nullptr (not armed, book closed, no page, unknown class). Every
// read is guarded; safe from any thread.
const char* ui_state_page();

// "menu" / "book" / "modal" / "loading" / "page" / "root" / "cinematic"; nullptr when out of range.
const char* ui_kind_name(UiKind kind);

// ---- part trace (R.trace) --------------------------------------------------
// The same two runners report when a WATCHED component's active bit changes:
// a state or event switching on or off. Off until a pointer is watched; while
// on, the runner checks each state's watches under one lock. Lua drains its
// own queue on its tick. No Lua runs inside an activation.
struct UiTraceEvent {
    std::uintptr_t ptr;
    bool on;             // active after the change
    std::uint64_t ms;    // GetTickCount64 when the runner returned
};
// Watch `ptr` (arming the runners first). false + why when they can't be armed.
bool ui_trace_watch(lua_State* owner, std::uintptr_t ptr, std::string* why = nullptr);
void ui_trace_clear(lua_State* owner);
void ui_trace_unwatch(lua_State* owner, std::uintptr_t ptr);
// Queued changes, oldest first; `dropped` = changes lost to a full buffer.
std::vector<UiTraceEvent> ui_trace_take(lua_State* owner, std::size_t* dropped);

// The runner and Lua bindings hold the trace lock while using this store.
class UiTraces {
    struct Trace {
        std::unordered_map<std::uintptr_t, bool> watch;
        std::vector<UiTraceEvent> buf;
        std::size_t dropped = 0;
    };
    std::unordered_map<lua_State*, Trace> traces;
public:
    void watch(lua_State* owner, std::uintptr_t ptr, bool active);
    void unwatch(lua_State* owner, std::uintptr_t ptr);
    void clear(lua_State* owner) { traces.erase(owner); }
    bool watching() const;
    void after(std::uintptr_t ptr, bool activated);
    std::vector<UiTraceEvent> take(lua_State* owner, std::size_t* dropped);
};
// Inverse of ui_kind_name; false for an unknown name.
bool ui_kind_from_name(const char* name, UiKind* out);

} // namespace rsmm
