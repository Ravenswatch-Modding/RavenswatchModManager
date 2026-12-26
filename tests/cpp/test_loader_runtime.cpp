// Native Windows x64 runtime tests for the RSMM loader (audit L1-L16).
// Links directly against the real loader C++ translation units (mem_safe,
// fn_call, fn_resolver, hook_lua, script_lua, loader, health, watchpoint) so
// VEH fault recovery, Windows x64 ABI thunks, .pdata/.text checks, MinHook
// detours, Lua sandbox isolation, and cross-thread override locking all run
// for real rather than under mocks.

#define WIN32_LEAN_AND_MEAN
#include <windows.h>

extern "C" {
#include "lua.h"
#include "lauxlib.h"
#include "lualib.h"
}

#include "MinHook.h"
#include "fn_call.h"
#include "fn_resolver.h"
#include "health.h"
#include "hook_hud.h"
#include "hook_lua.h"
#include "hook_ui_state.h"
#include "loader.h"
#include "mem_safe.h"
#include "script_lua.h"
#include "watchpoint.h"

#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

namespace fs = std::filesystem;

namespace rsmm {
std::recursive_mutex& script_lua_mutex();
}

namespace {

int g_pass = 0;
int g_fail = 0;

#define CHECK(cond, msg)                                                       \
    do {                                                                       \
        if (cond) {                                                            \
            ++g_pass;                                                          \
        } else {                                                               \
            std::printf("FAIL [line %d]: %s\n", __LINE__, (msg));              \
            ++g_fail;                                                          \
        }                                                                      \
    } while (0)

// Non-inlineable test targets for fn_call, fn_resolver, and hook_lua.
// Large enough (>16 bytes) and non-leaf (calls volatile sink / performs real
// work) so MSVC/GCC emit a .pdata RUNTIME_FUNCTION entry and MinHook can
// splice a 5-byte/14-byte jump cleanly.
volatile std::int64_t g_sink = 0;

__attribute__((noinline, noipa))
int target_add_ints(int a, int b, int c, int d, int e, int f, int g, int h) {
    int sum = a + b + c + d + e + f + g + h;
    g_sink = sum;
    return sum;
}

__attribute__((noinline, noipa))
double target_mixed_abi(int a, float b, double c, int d, std::int64_t e) {
    double out = static_cast<double>(a) + static_cast<double>(b) + c
               + static_cast<double>(d) + static_cast<double>(e);
    g_sink = static_cast<std::int64_t>(out);
    return out;
}

__attribute__((noinline, noipa))
float target_float_ret(float x, float y) {
    float r = x * 2.0f + y;
    g_sink = static_cast<std::int64_t>(r);
    return r;
}

__attribute__((noinline, noipa))
int target_hooked_fn(int a, int b) {
    int r = (a * 3) + (b * 5) + 7;
    g_sink = r;
    return r;
}

void write_text(const fs::path& p, const std::string& content) {
    std::error_code ec;
    fs::create_directories(p.parent_path(), ec);
    std::ofstream f(p, std::ios::binary | std::ios::trunc);
    f.write(content.data(), static_cast<std::streamsize>(content.size()));
}

std::string read_text(const fs::path& p) {
    std::ifstream f(p, std::ios::binary);
    return std::string((std::istreambuf_iterator<char>(f)),
                       std::istreambuf_iterator<char>());
}

// ---------------------------------------------------------------------------
// 1. mem_safe: page checks + VEH fault recovery
// ---------------------------------------------------------------------------
void test_mem_safe() {
    std::uint64_t val = 0x1122334455667788ull;
    std::uint64_t out = 0;
    CHECK(rsmm::mem_load(reinterpret_cast<std::uintptr_t>(&val), &out) && out == val,
          "mem_load reads valid stack uint64");

    std::uint64_t nv = 0xaabbccddeeff0011ull;
    CHECK(rsmm::mem_copy_to(reinterpret_cast<std::uintptr_t>(&val), &nv, sizeof(nv)) && val == nv,
          "mem_copy_to writes valid stack uint64");

    CHECK(!rsmm::mem_accessible(0, 8, false), "mem_accessible rejects null");
    CHECK(!rsmm::mem_accessible(0x1000, 8, false), "mem_accessible rejects < 64KiB");
    CHECK(!rsmm::mem_accessible(0x0000800000000000ull, 8, false),
          "mem_accessible rejects non-canonical high address");
    CHECK(!rsmm::mem_accessible(0x00007fffffffffff0ull, 0x100, false),
          "mem_accessible rejects address+size wrap");

    void* noacc = VirtualAlloc(nullptr, 0x1000, MEM_COMMIT | MEM_RESERVE, PAGE_NOACCESS);
    CHECK(noacc != nullptr, "VirtualAlloc PAGE_NOACCESS");
    if (noacc) {
        CHECK(!rsmm::mem_load(noacc, &out), "mem_load refuses PAGE_NOACCESS");
        VirtualFree(noacc, 0, MEM_RELEASE);
    }

    void* ro = VirtualAlloc(nullptr, 0x1000, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    CHECK(ro != nullptr, "VirtualAlloc for PAGE_READONLY VEH test");
    if (ro) {
        std::memcpy(ro, "hello-rsmm", 11);
        DWORD oldp = 0;
        VirtualProtect(ro, 0x1000, PAGE_READONLY, &oldp);
        char sbuf[32] = {};
        CHECK(rsmm::mem_read_cstr(reinterpret_cast<std::uintptr_t>(ro), sbuf, sizeof(sbuf)) == 10
              && std::strcmp(sbuf, "hello-rsmm") == 0,
              "mem_read_cstr reads RO string");
        CHECK(!rsmm::mem_copy_to(reinterpret_cast<std::uintptr_t>(ro), &nv, sizeof(nv)),
              "mem_copy_to refuses PAGE_READONLY");
        // Direct fault-recovery test: mem_store_unchecked skips VirtualQuery and
        // relies on the VEH catching the AV inside rsmm_fault_copy.
        CHECK(!rsmm::mem_store_unchecked(reinterpret_cast<std::uintptr_t>(ro), &nv, sizeof(nv)),
              "mem_store_unchecked recovers via VEH on PAGE_READONLY write fault");
        VirtualFree(ro, 0, MEM_RELEASE);
    }
}

// ---------------------------------------------------------------------------
// 2. fn_call_raw_ret: Windows x64 ABI register + stack spill
// ---------------------------------------------------------------------------
void test_fn_call() {
    const std::uint64_t args8[8] = {1, 2, 3, 4, 5, 6, 7, 8};
    const auto r8 = rsmm::fn_call_raw_ret(
        reinterpret_cast<std::uintptr_t>(&target_add_ints), 'i', "iiiiiiii", args8);
    CHECK(static_cast<int>(r8) == 36, "fn_call_raw_ret 8-arg int sum == 36");

    const float fb = 1.5f;
    std::uint32_t fb_bits = 0;
    std::memcpy(&fb_bits, &fb, sizeof(fb_bits));
    const double dc = 2.25;
    std::uint64_t dc_bits = 0;
    std::memcpy(&dc_bits, &dc, sizeof(dc_bits));
    const std::uint64_t mixed[5] = {10, fb_bits, dc_bits, 20, 30};
    const auto rm = rsmm::fn_call_raw_ret(
        reinterpret_cast<std::uintptr_t>(&target_mixed_abi), 'd', "ifdil", mixed);
    double dm = 0.0;
    std::memcpy(&dm, &rm, sizeof(dm));
    CHECK(std::fabs(dm - 63.75) < 1e-9, "fn_call_raw_ret mixed int/float/double ABI == 63.75");

    const float fx = 3.5f, fy = 1.25f;
    std::uint32_t fx_bits = 0, fy_bits = 0;
    std::memcpy(&fx_bits, &fx, sizeof(fx_bits));
    std::memcpy(&fy_bits, &fy, sizeof(fy_bits));
    const std::uint64_t fargs[2] = {fx_bits, fy_bits};
    const auto rf = rsmm::fn_call_raw_ret(
        reinterpret_cast<std::uintptr_t>(&target_float_ret), 'f', "ff", fargs);
    float fr = 0.0f;
    std::uint32_t rf_lo = static_cast<std::uint32_t>(rf);
    std::memcpy(&fr, &rf_lo, sizeof(fr));
    CHECK(std::fabs(fr - 8.25f) < 1e-6f, "fn_call_raw_ret float return via XMM0 == 8.25");
}

// ---------------------------------------------------------------------------
// 3. fn_resolver: L1 .text check, L9 32-bit RVA wraparound, L15 JSON parse
// ---------------------------------------------------------------------------
void test_fn_resolver(const fs::path& tmp_root) {
    const auto fn_va = reinterpret_cast<std::uintptr_t>(&target_hooked_fn);
    CHECK(rsmm::fn_in_text_section(fn_va), "L1: fn_in_text_section true for exe .text function");
    int stack_var = 0;
    CHECK(!rsmm::fn_in_text_section(reinterpret_cast<std::uintptr_t>(&stack_var)),
          "L1: fn_in_text_section false for stack address");
    const auto k32_va = reinterpret_cast<std::uintptr_t>(
        GetProcAddress(GetModuleHandleA("kernel32.dll"), "GetCurrentProcessId"));
    CHECK(k32_va != 0 && !rsmm::fn_in_text_section(k32_va),
          "L1: fn_in_text_section false for kernel32 export");

    CHECK(rsmm::fn_is_function_start(fn_va),
          "L9: fn_is_function_start true for real function entry");
    CHECK(!rsmm::fn_is_function_start(fn_va + 4),
          "L9: fn_is_function_start false mid-function");
    // L9: 64-bit address at va + 2^32 has the exact same low-32-bit RVA.
    CHECK(!rsmm::fn_is_function_start(fn_va + 0x100000000ull),
          "L9: fn_is_function_start rejects va + 0x100000000 wraparound");

    // L15: test nlohmann::json pattern parsing (missing match_index defaults to 0,
    // malformed entries dropped without breaking valid ones).
    const auto* bytes = reinterpret_cast<const std::uint8_t*>(fn_va);
    char pat[128] = {};
    int pos = 0;
    for (int i = 0; i < 16; ++i) {
        pos += std::snprintf(pat + pos, sizeof(pat) - pos, "%s%02x", i ? " " : "", bytes[i]);
    }
    const fs::path data_dir = tmp_root / "data";
    write_text(data_dir / "function_patterns.json",
               std::string("[\n")
               + "  {\"name\": \"bad_wild\", \"pattern\": \"?? ??\"},\n"
               + "  {\"name\": \"TargetHooked\", \"pattern\": \"" + pat + "\"},\n"
               + "  {\"name\": \"NeighborWithIndex\", \"pattern\": \"90 90\", \"match_index\": 99}\n"
               + "]\n");
    _putenv_s("RSMM_DATA", data_dir.string().c_str());
    CHECK(rsmm::fn_resolver_init(), "L15: fn_resolver_init parses JSON");
    CHECK(rsmm::fn_resolve("TargetHooked") == fn_va,
          "L15: fn_resolve resolves entry with omitted match_index (does not inherit neighbor 99)");
    CHECK(rsmm::fn_resolve("bad_wild") == 0,
          "L15: malformed all-wildcard pattern dropped");
}

// ---------------------------------------------------------------------------
// 4. hook_lua: L3 ownership, L4 non-throwing pull_ret, L7 generation ABA
// ---------------------------------------------------------------------------
void test_hook_lua() {
    CHECK(MH_Initialize() == MH_OK, "MH_Initialize");

    lua_State* LA = luaL_newstate();
    lua_State* LB = luaL_newstate();
    luaL_openlibs(LA);
    luaL_openlibs(LB);

    const auto va = reinterpret_cast<std::uintptr_t>(&target_hooked_fn);
    using TargetFn = int (*)(int, int);
    TargetFn volatile call_target = &target_hooked_fn;
    CHECK(call_target(2, 3) == 28, "unhooked baseline (2*3 + 3*5 + 7 == 28)");

    // Install hook #1 from LA that captures `next`, calls it, and adds 100.
    CHECK(luaL_dostring(LA,
        "saved_next = nil\n"
        "return function(a, b, next_fn)\n"
        "  saved_next = next_fn\n"
        "  return next_fn(a, b) + 100\n"
        "end") == LUA_OK, "compile hook #1 callback");
    const int ref1 = luaL_ref(LA, LUA_REGISTRYINDEX);
    const int h1 = rsmm::hook_lua_install(va, "iii", LA, ref1, "mod_a");
    CHECK(h1 >= 0, "hook_lua_install #1 succeeds");
    CHECK(call_target(2, 3) == 128, "hook #1 overrides return via next() + 100");

    // L3: LB cannot uninstall LA's hook.
    CHECK(!rsmm::hook_lua_uninstall(h1, LB), "L3: cross-VM hook_lua_uninstall rejected");
    CHECK(rsmm::hook_lua_active_count() == 1, "L3: hook still active after cross-VM reject");

    // Uninstall hook #1 properly with LA.
    CHECK(rsmm::hook_lua_uninstall(h1, LA), "hook_lua_uninstall #1 by owner succeeds");
    CHECK(call_target(2, 3) == 28, "unhooked target returns baseline 28");

    // L4 + L7: Install hook #2 on the SAME slot (next generation) whose callback
    // returns a table (invalid for 'i'). Must NOT longjmp/deadlock script_lua_mutex().
    CHECK(luaL_dostring(LA,
        "return function(a, b, next_fn) return { bad = true } end") == LUA_OK,
        "compile hook #2 bad-return callback");
    const int ref2 = luaL_ref(LA, LUA_REGISTRYINDEX);
    const int h2 = rsmm::hook_lua_install(va, "iii", LA, ref2, "mod_a");
    CHECK(h2 >= 0 && h2 != h1, "L7: reinstalled hook on same slot gets new generation handle");

    // L7 handle ABA: old handle h1 must not uninstall hook #2.
    CHECK(!rsmm::hook_lua_uninstall(h1, LA), "L7: stale handle h1 cannot uninstall hook #2");
    CHECK(rsmm::hook_lua_active_count() == 1, "L7: hook #2 still active after stale handle");

    // L4 pull_ret: bad return type returns 0 cleanly without deadlocking g_mu.
    CHECK(call_target(2, 3) == 0, "L4: bad return type returns 0 safely");
    {
        // Verify another thread can still lock script_lua_mutex() (not stuck locked!).
        std::atomic<bool> got_lock{false};
        std::thread([&] {
            std::unique_lock<std::recursive_mutex> lk(rsmm::script_lua_mutex(), std::try_to_lock);
            got_lock.store(lk.owns_lock());
        }).join();
        CHECK(got_lock.load(), "L4: script_lua_mutex() was not leaked after bad pull_ret");
    }

    // L7 `next` closure ABA: invoking saved_next from hook #1 while hook #2
    // occupies the same slot must raise instead of calling hook #2's trampoline.
    CHECK(luaL_dostring(LA, "local ok, err = pcall(saved_next, 1, 2); return not ok") == LUA_OK
          && lua_toboolean(LA, -1) == 1,
          "L7: stale next() closure from hook #1 rejected on slot reuse");
    lua_pop(LA, 1);

    CHECK(rsmm::hook_lua_uninstall(h2, LA), "hook_lua_uninstall #2 succeeds");
    CHECK(call_target(2, 3) == 28, "target back to baseline 28 after uninstall #2");

    lua_close(LB);
    lua_close(LA);
}

// Exercise the runner's trace store without installing game detours.
void test_trace_owners() {
    auto* a = luaL_newstate();
    auto* b = luaL_newstate();
    rsmm::UiTraces traces;
    std::uint8_t part[0x65] = {};
    const auto ptr = reinterpret_cast<std::uintptr_t>(part);
    traces.watch(a, ptr, false);
    traces.watch(b, ptr, false);
    part[0x64] = 0x08;
    traces.after(ptr, true);
    std::size_t dropped = 0;
    auto first = traces.take(a, &dropped);
    auto second = traces.take(b, &dropped);
    CHECK(first.size() == 1 && second.size() == 1 && first[0].on && second[0].on
          && first[0].ms == second[0].ms, "both owners receive the same activation");
    traces.unwatch(a, ptr);
    part[0x64] = 0;
    traces.after(ptr, false);
    CHECK(traces.take(a, &dropped).empty(), "unwatch stops only the caller's events");
    traces.clear(a);
    CHECK(traces.watching() && traces.take(b, &dropped).size() == 1,
          "clear preserves the other owner's watch and queue");
    for (int i = 0; i < 4096; ++i) traces.after(ptr, true);
    traces.watch(a, ptr, false);
    traces.after(ptr, true);
    CHECK(traces.take(a, &dropped).size() == 2 && dropped == 0,
          "a full queue cannot drop another owner's pulse");
    CHECK(traces.take(b, &dropped).size() == 8192 && dropped == 2,
          "the full queue counts both dropped edges");
    traces.after(ptr, true);
    traces.clear(a);
    traces.unwatch(b, ptr);
    CHECK(!traces.watching() && traces.take(a, &dropped).empty(),
          "the last unwatch disarms tracing and a cleared owner has no backlog");
    CHECK(traces.take(b, &dropped).size() == 2 && dropped == 0,
          "unwatch preserves queued changes and take resets drops");
    traces.clear(b);
    lua_close(b);
    lua_close(a);
}

// ---------------------------------------------------------------------------
// 5. script_lua sandbox, ownership, cross-page poke, atomic_write, L6 race
// ---------------------------------------------------------------------------
void test_script_lua_and_loader(const fs::path& tmp_root) {
    const fs::path game_dir = tmp_root / "game";
    const fs::path mods_dir = game_dir / "mods";
    fs::create_directories(mods_dir);

    // Prepare Loader with a minimal asset map and two mods.
    const fs::path asset_map = game_dir / "asset_map.json";
    write_text(asset_map, "{\"EncodedLeaf.bin\": \"decoded\\\\leaf.bin\"}\n");
    rsmm::Loader::get().init(game_dir);
    CHECK(rsmm::Loader::get().load_asset_map(asset_map), "load_asset_map");
    rsmm::health::init(mods_dir, "test-sess");

    std::string why;
    _putenv_s("RSMM_DISABLE_UI_HUD", "1");
    CHECK(rsmm::hud_gauge_new(0, 0, 10, 10, 1, 1, 1, 1, nullptr, &why) == 0
          && why == "disabled by RSMM_DISABLE_UI_HUD", "disabled HUD refuses pending gauges");
    _putenv_s("RSMM_DISABLE_UI_HUD", "");
    const int gauge = rsmm::hud_gauge_new(0, 0, 10, 10, 1, 1, 1, 1, nullptr, &why);
    CHECK(gauge != 0, "pending gauges are accepted before HUD installation");
    rsmm::hud_gauge_remove(gauge);

    // Use the real SDK so require("rsmm") exercises its public view.
    const auto loader = fs::path(__FILE__).parent_path().parent_path().parent_path() / "src/loader";
    const auto sdk = game_dir / "rsmm/lib";
    fs::create_directories(sdk);
    fs::copy(loader / "lib", sdk, fs::copy_options::recursive);
    fs::copy(loader / "lua/rsmm", sdk / "rsmm", fs::copy_options::recursive);

    // Mod A: verifies L1, L2, L3, L4, L10 (containment) with RSMM_ALLOW_RAW_NATIVE unset.
    const fs::path mod_a = mods_dir / "mod_a";
    const fs::path mod_b = mods_dir / "mod_b";
    fs::create_directories(mod_a);
    fs::create_directories(mod_b);
    write_text(mod_a / "manifest.toml", "[mod]\nid = \"mod_a\"\nname = \"Mod A\"\nenabled = true\n");
    write_text(mod_b / "manifest.toml", "[mod]\nid = \"mod_b\"\nname = \"Mod B\"\nenabled = true\n");
    write_text(mod_a / "ok.bin", "good");
    write_text(tmp_root / "outside.bin", "secret");

    write_text(mod_a / "init.lua", R"LUA(
assert(os.getenv == nil, "L2: os.getenv must be nil")
assert(os.execute == nil, "L2: os.execute must be nil")
assert(io == nil, "L2: io must be nil")
assert(debug == nil, "L2: debug must be nil")
assert(load == nil, "L2: load must be nil")
assert(package.searchpath == nil, "L2: package.searchpath must be nil")
assert(package.loadlib == nil, "L2: package.loadlib must be nil")

-- L1: raw native bindings hidden by default
assert(rsmm.hook == nil, "L1: rsmm.hook must be nil by default")
assert(rsmm.unhook == nil, "L1: rsmm.unhook must be nil by default")
assert(rsmm._internal.call == nil, "L1: _internal.call must be nil by default")
assert(rsmm._internal.poke == nil, "L1: _internal.poke must be nil by default")
assert(rsmm._internal.read_u64 == nil, "L1: _internal.read_u64 must be nil by default")
assert(rsmm._internal.write_u64 == nil, "L1: _internal.write_u64 must be nil by default")
assert(rsmm._internal.watch_set == nil, "L1: _internal.watch_set must be nil by default")
local public = require("rsmm")._internal
for _, key in ipairs({"observe_append", "observe_enabled", "flag"}) do
    assert(rsmm._internal[key] == nil, "global leaked " .. key)
    assert(public == nil or public[key] == nil, "SDK leaked " .. key)
end

-- L3: cross-mod quarantine and mods_menu_set rejected
assert(rsmm._internal.health_disable("mod_b", "evil") == false,
       "L3: mod_a must not disable mod_b")
local ok_mm, why_mm = rsmm._internal.mods_menu_set("mod_b", "@enabled", 1)
assert(ok_mm == nil and type(why_mm) == "string",
       "L3: non-builtin mod must not call mods_menu_set")

-- L4: error paths with C++ locals must unwind cleanly
local ok_emit = pcall(rsmm.emit, "mod_a:bad", { bad = function() end })
assert(not ok_emit, "L4: emit with function payload raises cleanly")
local ok_me = pcall(rsmm._internal.ui_menus_set_entry, "id", "title", "page", {})
assert(not ok_me, "L4: ui_menus_set_entry bad arg raises cleanly")

-- L10: asset override containment
local dir = rsmm.mod_dir()
assert(rsmm.register_asset_override("decoded/leaf.bin", dir .. "/../outside.bin") == false,
       "L10: traversal override rejected")
assert(rsmm.register_asset_override("decoded/leaf.bin", dir .. "/ok.bin") == true,
       "L10: in-mod override accepted")
rsmm.commit()

-- L16: state_write uses atomic_write_file
assert(rsmm._internal.state_write("hello=1\n") == true, "L16: state_write succeeds")
assert(rsmm._internal.state_read() == "hello=1\n", "L16: state_read round-trips")

-- L3: self-disable is allowed
assert(rsmm._internal.health_disable(nil, "self-check") == true,
       "L3: mod may disable itself")
)LUA");

    rsmm::Loader::get().scan_mods(mods_dir);
    _putenv_s("RSMM_ALLOW_RAW_NATIVE", "");
    const bool mod_a_ok = rsmm::script_run_mod_init("mod_a", mod_a);
    if (!mod_a_ok) {
        std::printf("  mod_a last_error: %s\n", rsmm::health::last_error("mod_a").c_str());
    }
    CHECK(mod_a_ok, "L1/L2/L3/L4/L10: sandboxed mod_a init.lua passed all assertions");
    const auto ovr = rsmm::Loader::get().lookup_override(L"C:\\game\\EncodedLeaf.bin");
    CHECK(ovr.has_value() && ovr->filename() == "ok.bin",
          "L6/L10: committed override resolves by value to ok.bin");
    CHECK(!rsmm::health::is_disabled("mod_b"), "L3: mod_b remained enabled");
    CHECK(rsmm::health::is_disabled("mod_a"), "L3: mod_a self-disable recorded");
    CHECK(!fs::exists(mod_a / ".rsmm_state.tmp"), "L16: no leftover .tmp after state_write");

    // L6: concurrent lookup_override + add_mod_file + apply_overrides stress test.
    {
        std::atomic<bool> stop{false};
        std::thread reader([&] {
            while (!stop.load(std::memory_order_relaxed)) {
                auto p = rsmm::Loader::get().lookup_override(L"C:\\game\\EncodedLeaf.bin");
                (void)p;
            }
        });
        for (int i = 0; i < 100; ++i) {
            rsmm::Loader::get().add_mod_file("mod_b", rsmm::ModFile{"decoded/leaf.bin", mod_a / "ok.bin"});
            rsmm::Loader::get().apply_overrides();
        }
        stop.store(true, std::memory_order_relaxed);
        reader.join();
        CHECK(true, "L6: concurrent lookup_override + apply_overrides completed cleanly");
    }

    // L10: cross-page poke with RSMM_ALLOW_RAW_NATIVE=1 restores EACH page's own protection.
    {
        auto* pages = static_cast<std::uint8_t*>(
            VirtualAlloc(nullptr, 0x2000, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE));
        CHECK(pages != nullptr, "VirtualAlloc 2 pages for cross-page poke");
        if (pages) {
            DWORD oldp = 0;
            VirtualProtect(pages, 0x1000, PAGE_READONLY, &oldp);
            const auto straddle = reinterpret_cast<std::uintptr_t>(pages + 0x1000 - 4);
            const fs::path mod_raw = mods_dir / "mod_raw";
            fs::create_directories(mod_raw);
            char script_buf[512];
            std::snprintf(script_buf, sizeof(script_buf),
                "assert(rsmm.hook ~= nil, 'L1: raw native opt-in exposes hook')\n"
                "local I = require('rsmm')._internal\n"
                "assert(I == rsmm._internal and type(I.observe_append) == 'function')\n"
                "assert(I.observe_enabled() == true and I.flag == nil)\n"
                "assert(rsmm._internal.poke(%llu, 0x1122334455667788, 8) == true, 'L10: cross-page poke')\n",
                static_cast<unsigned long long>(straddle));
            write_text(mod_raw / "init.lua", script_buf);
            _putenv_s("RSMM_ALLOW_RAW_NATIVE", "1");
            _putenv_s("RSMM_OBSERVE", "1");
            CHECK(rsmm::script_run_mod_init("mod_raw", mod_raw),
                  "L1/L10: raw-enabled mod_raw cross-page poke succeeded");
            _putenv_s("RSMM_ALLOW_RAW_NATIVE", "");
            _putenv_s("RSMM_OBSERVE", "");

            std::uint64_t written = 0;
            std::memcpy(&written, pages + 0x1000 - 4, 8);
            CHECK(written == 0x1122334455667788ull, "L10: cross-page poke wrote all 8 bytes");

            MEMORY_BASIC_INFORMATION mbi0{}, mbi1{};
            VirtualQuery(pages, &mbi0, sizeof(mbi0));
            VirtualQuery(pages + 0x1000, &mbi1, sizeof(mbi1));
            CHECK(mbi0.Protect == PAGE_READONLY,
                  "L10: page 0 protection restored to PAGE_READONLY");
            CHECK(mbi1.Protect == PAGE_READWRITE,
                  "L10: page 1 protection preserved as PAGE_READWRITE");
            VirtualFree(pages, 0, MEM_RELEASE);
        }
    }

    // L16: atomic_write_file direct check.
    {
        const fs::path dst = tmp_root / "atomic_test.txt";
        CHECK(rsmm::atomic_write_file(dst, "v1"), "L16: atomic_write_file v1");
        CHECK(read_text(dst) == "v1", "L16: read back v1");
        CHECK(rsmm::atomic_write_file(dst, "version-2"), "L16: atomic_write_file overwrite");
        CHECK(read_text(dst) == "version-2", "L16: read back version-2");
        CHECK(!fs::exists(tmp_root / "atomic_test.txt.tmp"), "L16: no leftover .tmp");
    }

    rsmm::script_shutdown_all();
    rsmm::watch_shutdown();
}

} // namespace

int main() {
    const fs::path tmp_root =
        fs::temp_directory_path() / ("rsmm_loader_test_" + std::to_string(GetCurrentProcessId()));
    std::error_code ec;
    fs::remove_all(tmp_root, ec);
    fs::create_directories(tmp_root, ec);

    test_mem_safe();
    test_fn_call();
    test_fn_resolver(tmp_root);
    test_hook_lua();
    test_trace_owners();
    test_script_lua_and_loader(tmp_root);

    MH_Uninitialize();
    rsmm::Loader::get().shutdown();
    rsmm::mem_safe_shutdown();
    fs::remove_all(tmp_root, ec);

    std::printf("test_loader_runtime: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}
