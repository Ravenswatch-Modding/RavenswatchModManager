-- R.agent — let a coding agent drive a run from outside the game.
--
--     R.agent.serve()   -- the rsmm-agent mod's whole init.lua
--
-- WHY. An agent that changed a mod could only ask a person to play it. With
-- this, `rsmm agent call give.by_name Some_Item` grants the item in the running
-- game and prints the answer, and `rsmm agent trace` shows which parts ran.
--
-- HOW. `rsmm agent on` plants the rsmm-agent mod, whose init.lua calls
-- serve(). The CLI appends one JSON request per line to
-- <game>/mods/_agent_in.jsonl: { "id": 1, "call": "hp.set", "args": [100] }.
-- Each tick the loader hands the new lines over; each call runs on the main
-- thread and its answer is appended to _agent_out.jsonl as
-- { "id": 1, "ok": true, "result": ... } or { "id": 1, "ok": false, "error": "..." }.
--
-- Only the calls in CALLS can be made: the channel is a file any local process
-- can write, so it reaches R's high-level calls and nothing else (no Lua
-- source, no addresses). "state" answers a snapshot of the run. "quit" closes
-- the game as Alt+F4 does (WM_CLOSE to its window, so it saves and shuts down
-- itself); any local process could already end the game, so it opens nothing.
return function(env)

local I, R = env.I, env.R
local M = {}

local CALLS = {
    "give.by_name", "give.by_index", "give.random", "give.owned", "give.find",
    "talent.grant", "talent.grant_all", "talent.list", "talent.pending",
    "xp.grant", "xp.level", "xp.set_level",
    "hp.get", "hp.max", "hp.set", "hp.heal", "hp.damage",
    "shards.get", "shards.add", "shards.set",
    "stat.get", "stat.names", "stat.modify",
    "ability.reset_cooldown", "ability.add_charge",
    "run.active", "run.playing", "run.next_chapter", "run.win", "run.lose",
    "hero.name", "hero.ready", "hero.position", "entity.part",
    "events.seen", "events.count", "events.list",
    "ui.open", "ui.any", "ui.page", "ui.book", "ui.is_open",
    "trace.start", "trace.stop", "trace.events", "trace.watching",
    "observe.start", "observe.stop", "observe.take", "observe.status",
    "input.press", "input.actions",
    "plan.play", "plan.status", "plan.stop",
    "damage.enable", "damage.reset", "damage.total", "damage.engine_totals",
    "spawn.named", "spawn.ring", "spawn.why",
}
local ALLOWED = {}
for _, c in ipairs(CALLS) do ALLOWED[c] = true end

local function resolve(call)
    if not ALLOWED[call] then return nil end
    local mod, fn = call:match("^(%w+)%.([%w_]+)$")
    local t = R[mod]
    return type(t) == "table" and type(t[fn]) == "function" and t[fn] or nil
end

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end

-- The hero this player picked in the lobby, as the lobby's RequestedHero id
-- (the hero's index in the LiveOps versiondef, which the CLI maps to a name),
-- or nil while the lobby has not said.
local function lobby_hero()
    local members = R.lobby and try(R.lobby.members)
    if type(members) ~= "table" then return nil end
    local me = R.player and try(R.player.name)
    for _, m in ipairs(members) do
        if m.name == me or #members == 1 then return m.hero_id end
    end
end

-- The hero the hero-select cursor is on, read from the page's controller
-- (oCDtEntityCpntSelectHeroBookPageUiController, the `ptr` R.ui tracks for
-- HeroSelectPage): +0x1c8 the hero shown, +0x198 the picked portrait,
-- +0x1f0/+0x1f8 the portraits (slot 0 = Random), +0x200/+0x208 the hero defs
-- (slot n shows def n-1), each
-- portrait's def at +0x238 -> +0x78. The same layout R.hero.on_random_pick
-- reads (HeroSelect_PortraitPicked). The def index is the id the lobby's
-- RequestedHero uses. Reads are page-guarded and cross-checked (the portrait's
-- def must be the def at its slot), so a moved layout reads as nil, not wrong.
-- { id, name, via } on a hero, { random = true } on Random, { why } when the
-- page is open but unreadable, nil off the page.
local function hero_cursor()
    local open = R.ui and try(R.ui.open)
    if type(open) ~= "table" or not I.read_u64 then return nil end
    local grid
    for _, c in ipairs(open) do
        if c.class == "HeroSelectPage" then grid = c.ptr end
    end
    if not grid then return nil end
    if not R.ptr.has_vtable(grid) then return { why = "the page has no vtable" } end
    local defs, count = I.read_u64(grid + 0x200), I.read_u32(grid + 0x208)
    if not (R.ptr.plausible(defs) and count and count >= 1 and count <= 64) then
        return { why = ("hero list unreadable (defs %s, count %s)"):format(tostring(defs), tostring(count)) }
    end
    local function index_of(def)
        for i = 0, count - 1 do
            if I.read_u64(defs + i * 8) == def then return i end
        end
    end
    local function hero(def, via)
        return { id = index_of(def), name = env.hero_folder and env.hero_folder(def) or nil, via = via }
    end
    -- The hero the page shows (+0x1c8 -> +0x78): its model and story follow
    -- the cursor (b9c3 FUN_1403e52d0 reads it as the hero being looked at).
    local shown = I.read_u64(grid + 0x1c8)
    local sdef = R.ptr.plausible(shown) and I.read_u64(shown + 0x78)
    if sdef and index_of(sdef) then return hero(sdef, "shown") end
    if sdef == 0 then return { random = true, via = "shown" } end    -- Random shows no hero
    -- Only when the shown hero is unreadable: the picked portrait (+0x198), with
    -- Random at slot 0 of +0x1f0. It can stay on Random while the cursor moves.
    local focused = I.read_u64(grid + 0x198)
    -- The grid pads its last row with empty slots, so there can be more than count + 1.
    local portraits, slots = I.read_u64(grid + 0x1f0), I.read_u32(grid + 0x1f8)
    local listed = R.ptr.plausible(focused) and R.ptr.plausible(portraits) and (slots or 0) >= count + 1
    if listed then
        if I.read_u64(portraits) == focused then return { random = true, via = "portrait" } end
        for slot = 1, count do
            if I.read_u64(portraits + slot * 8) == focused then
                local holder = I.read_u64(focused + 0x238)
                local def = R.ptr.plausible(holder) and I.read_u64(holder + 0x78)
                if def and def == I.read_u64(defs + (slot - 1) * 8) then return hero(def, "portrait") end
            end
        end
    end
    return { why = ("no hero found (shown %s -> %s, focused %s, slots %s of %d)")
        :format(tostring(shown), tostring(sdef), tostring(focused), tostring(slots), count) }
end

-- Screens that stand between the script and the hero: every open controller
-- of a kind that takes input or hides the game. The CLI's `clear` step reads
-- this to know what to wait out and what to press through.
local BLOCKS = { menu = true, modal = true, cinematic = true, loading = true }
local function blocking()
    local open = R.ui and try(R.ui.open)
    if type(open) ~= "table" then return nil end
    local out = {}
    for _, c in ipairs(open) do
        if BLOCKS[c.kind] then out[#out + 1] = { kind = c.kind, class = c.class, flow = c.flow } end
    end
    return out
end

-- A snapshot an agent reads before and after its calls.
local function state()
    return {
        run = try(R.run.active) or false,
        hero = R.hero and try(R.hero.name) or nil,
        hp = R.hp and try(R.hp.get) or nil,
        hp_max = R.hp and try(R.hp.max) or nil,
        level = R.xp and try(R.xp.level) or nil,
        shards = R.shards and try(R.shards.get) or nil,
        ui = R.ui and try(R.ui.open) or nil,
        book = R.ui and try(R.ui.book) or nil,
        page = R.ui and try(R.ui.page) or nil,
        loading = R.ui and try(R.ui.is_open, "loading") or false,
        blocking = blocking(),
        lobby_hero = lobby_hero(),
        hero_cursor = hero_cursor(),
        tracing = R.trace and try(R.trace.watching) or 0,
    }
end

-- Results cross a JSON line: keep plain data, drop what cannot be encoded.
local function plain(v, depth)
    local t = type(v)
    if t == "nil" or t == "boolean" or t == "number" or t == "string" then return v end
    if t ~= "table" or (depth or 0) > 8 then return tostring(v) end
    local out = {}
    for k, x in pairs(v) do
        if type(k) == "string" or type(k) == "number" then out[k] = plain(x, (depth or 0) + 1) end
    end
    return out
end

function M.handle(req)
    local id = req.id
    if req.bad then return { id = id, ok = false, error = "not a JSON object: " .. tostring(req.bad) } end
    if type(req.call) ~= "string" then return { id = id, ok = false, error = "no call" } end
    if req.call == "state" then return { id = id, ok = true, result = state() } end
    if req.call == "calls" then return { id = id, ok = true, result = CALLS } end
    if req.call == "quit" then
        if not I.game_close then return { id = id, ok = false, error = "quit needs a newer loader" } end
        if not I.game_close() then return { id = id, ok = false, error = "no game window found" } end
        return { id = id, ok = true, result = true }
    end
    local f = resolve(req.call)
    if not f then return { id = id, ok = false, error = "not an agent call: " .. req.call .. " (see `calls`)" } end
    local args = type(req.args) == "table" and req.args or {}
    local res = table.pack(pcall(f, table.unpack(args, 1, #args)))
    if not res[1] then return { id = id, ok = false, error = tostring(res[2]) } end
    -- R's calls refuse with `nil, reason` (some with `false, reason`): an agent
    -- must see that as a failure.
    if (res[2] == nil or res[2] == false) and type(res[3]) == "string" then
        return { id = id, ok = false, error = res[3] }
    end
    local result = res.n > 2 and plain({ table.unpack(res, 2, res.n) }) or plain(res[2])
    return { id = id, ok = true, result = result }
end

local _serving = false

--- Answer the CLI's requests (`rsmm agent`). The rsmm-agent mod calls this;
--- another mod has no reason to. false + why on a loader without the channel.
function M.serve()
    if _serving then return true end
    if not (I.agent_take and I.agent_put) then return false, "this loader has no agent channel (update the loader)" end
    _serving = true
    -- What is in the inbox now was sent to an earlier session, by a caller
    -- that timed out and gave up on it: a leftover `quit` or `input.press`
    -- must not run in this one. A live caller retries.
    local stale = I.agent_take()
    if stale and #stale > 0 then
        R.log(("[rsmm-agent] dropped %d request(s) left from before this session"):format(#stale))
    end
    I.agent_put({ id = 0, ok = true, result = "ready" })
    R.on("tick", function()
        local reqs = I.agent_take()
        if not reqs or #reqs == 0 then return end
        R.schedule.next_main(function()
            for _, req in ipairs(reqs) do I.agent_put(M.handle(req)) end
        end)
    end)
    return true
end

return M
end
