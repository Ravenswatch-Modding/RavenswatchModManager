-- R.observe — a flight recorder for a hero: everything that explains why a
-- button did or did not do what its mod built, on one clock, on disk.
--
--     R.observe.start()            -- a session; written to <game>/rsmm/observe/
--     R.observe.take(since_seq)    -- the newest records (the agent channel)
--     R.observe.stop()
--
-- Or with no agent and no code: the loader flag RSMM_OBSERVE (`rsmm observe
-- on`) starts a session in the loader's own state at every run start and
-- ends it at the run's end. `rsmm observe report` reads the files.
--
-- WHAT IS RECORDED (one JSON object per line; `t` = seconds on I.now(), the
-- GetTickCount64 clock R.trace stamps with, so every source lines up):
--
--   header   game build, enabled mods and versions, the hero (its name, and
--            the entity template it was built from: Hero_<id>_<skin>)
--   part     a part of the hero switched on or off (every named part)
--   epart    a part of an enemy the hero hit switched on or off (its states,
--            listeners and hit reactions: stun, stagger, statuses, dying)
--   enemy    an entity seen for the first time: label, settings name, pointer
--   hit      a damage hit: amount, dealt/taken, damage type, target, kill
--   event    a gameplay bus event of the hero or a known enemy, or any
--            modifier/status/damage one (ADD_MODIFIER decoded: stat key,
--            modifier id, duration, stack factor, source)
--   game     any other event the SDK publishes (skill_selected, run_end, ...)
--   stat     a hero stat changed (sampled twice a second, changes only)
--   value    one of the hero's value parts changed (60 sampled a second, in turn)
--   note     the recorder's own notes
--
-- WHY A FILE. A session must survive the game closing or crashing, must be
-- readable without an agent, and must compare against a later build (`rsmm
-- observe compare`). Records are flushed to disk every half second.
--
-- Reads only. The one engine call is R.entity.part's value evaluation, which
-- runs on the main thread behind its own checks.
return function(env)

local I, R = env.I, env.R
local M = {}

local FLUSH_EVERY  = 0.5
local STAT_EVERY   = 0.5
local VALUE_EVERY  = 1.0
local KEEP         = 20000      -- newest records kept in memory for take()
local MAX_ENEMIES  = 16         -- enemies whose parts are watched at once
local MAX_VALUES   = 400        -- hero value parts sampled
local VALUE_SLICE  = 60         -- of them per VALUE_EVERY
-- The hero's parts are read a slice per main-thread beat (~20 a second). All
-- at once, 3568 parts held the game for 0.4 s at the start of a run
-- (2026-12-18); a slice of 100 is about 11 ms, the whole hero about 2 s.
local PART_SLICE   = 100
local PART_EVERY   = 0.04
-- An enemy's parts worth watching: its states and what reacts to a hit.
local ENEMY_PARTS = { "State", "Listener", "Stun", "Stagger", "Bleed", "Poison",
                      "Ignite", "Chill", "Weak", "Vulnerable", "Marked", "Root",
                      "Dying", "Hit", "Status", "Knock", "Push" }
-- Bus events kept even when their entity is not the hero or a known enemy.
local ALWAYS = { "MODIFIER", "STATUS", "STUN", "STAGGER", "BLEED", "POISON",
                 "CHILL", "IGNITE", "DAMAGE", "KILL", "DEATH", "HEAL" }

local S = nil                   -- the running session
local damage_hooked = false     -- R.damage.on has no off: subscribe once

local function now() return (I.now and I.now()) or os.clock() end

local function f32(u)
    if type(u) ~= "number" then return nil end
    local ok, v = pcall(string.unpack, "<f", string.pack("<I4", math.floor(u) & 0xffffffff))
    return ok and v or nil
end

local function add(rec)
    if not S then return end
    S.seq = S.seq + 1
    rec.seq = S.seq
    rec.t = rec.t or now()
    -- A ring: the newest KEEP records, by seq. Shifting a full list moved
    -- 20,000 entries on every record.
    S.mem[S.seq % KEEP] = rec
    S.out[#S.out + 1] = rec
end

local function flush()
    if not S or #S.out == 0 then return end
    local batch = S.out
    S.out = {}
    local ok = I.observe_append and I.observe_append(S.name, batch)
    if not ok and not S.write_failed then
        S.write_failed = true
        R.log("[rsmm.observe] could not write rsmm/observe/" .. S.name
              .. ".jsonl (loader too old?); records stay in memory for take()")
    end
end

-- Entities -------------------------------------------------------------------

-- The entity's settings name (its .entity.ot path). Page-guarded reads only.
-- First the template hop R.hero.entity proved in game (R.interact.name on the
-- oCEntity); else the settings object (entity+0x28) points at its resource
-- path within its first 0x100 bytes, directly or through one more pointer.
-- nil when not found.
local function settings_name(ent)
    if R.interact and R.interact.name then
        local ok, n = pcall(R.interact.name, ent)
        if ok and type(n) == "string" and n ~= "" then return n end
    end
    local set = I.read_u64(ent + 0x28)
    if not set or set < 0x10000 then return nil end
    for off = 0, 0xf8, 8 do
        local p = I.read_u64(set + off)
        if p and p > 0x10000 then
            local s = I.read_cstr(p, 200)
            if s and s:find("%.entity%.ot$") then return s end
            local q = I.read_u64(p)
            if q and q > 0x10000 then
                s = I.read_cstr(q, 200)
                if s and s:find("%.entity%.ot$") then return s end
            end
        end
    end
    return nil
end

local function enemy_parts(ent)
    local out = {}
    for _, p in ipairs(R.entity._parts(ent) or {}) do
        if p.name then
            for _, w in ipairs(ENEMY_PARTS) do
                if p.name:find(w, 1, true) then out[#out + 1] = p; break end
            end
        end
    end
    return out
end

local function forget_enemy(e)
    if e.ptrs then R.trace.remove(e.ptrs) end
    S.enemies[e.ptr] = nil
    for i, entry in ipairs(S.order) do
        if entry == e then table.remove(S.order, i); break end
    end
end

-- Label non-enemy hits (barrels, bottles) as props, with their own count.
-- Keep only a label and settings name for an evicted enemy. Its parts and
-- dispatcher are no longer ours, and the address may come back in another fight.
local function label_of(ent, is_enemy)
    if not S or type(ent) ~= "number" or ent == 0 then return nil end
    if ent == S.hero_ent then return "hero" end
    local e = S.enemies[ent]
    if e then return e.label end
    if R.rtti.name(ent) ~= "oCEntity" then return nil end
    local name = settings_name(ent)
    local old = S.evicted[ent]
    S.evicted[ent] = nil
    local parts = enemy_parts(ent)
    e = { ptr = ent, name = name }
    if old and name and old.name == name then
        e.label = old.label
    else
        if is_enemy == false then
            S.prop_n = S.prop_n + 1
            e.label = "prop " .. S.prop_n
        else
            S.enemy_n = S.enemy_n + 1
            e.label = "enemy " .. S.enemy_n
        end
        add({ type = "enemy", label = e.label, ptr = string.format("0x%x", ent),
              name = name, parts = #parts })
    end
    -- Make room. Things with no watchable parts (a fence, a jar) go first, or a
    -- few of them would push out the enemies being watched.
    if #S.order >= MAX_ENEMIES then
        local first = S.order[1]
        for _, o in ipairs(S.order) do
            if not o.ptrs then first = o; break end
        end
        if not first.killed then
            S.evicted[first.ptr] = { label = first.label, name = first.name }
        end
        forget_enemy(first)
    end
    S.enemies[ent] = e
    S.order[#S.order + 1] = e
    if #parts > 0 and (R.trace.add(parts, e.label .. ": ") or 0) > 0 then
        e.ptrs = {}
        for _, p in ipairs(parts) do e.ptrs[#e.ptrs + 1] = p.ptr end
    end
    return e.label
end

-- A bus event's dispatcher is a sub-object of its entity, a little above it.
-- Only current enemies participate. Nothing is dereferenced.
local function entity_of_dispatcher(disp)
    disp = tonumber(disp)
    if not S or not disp then return nil end
    local best, gap = nil, 0x4000
    local function try(ent)
        local d = disp - ent
        if d > 0 and d < gap then best, gap = ent, d end
    end
    if S.hero_ent then try(S.hero_ent) end
    for ent in pairs(S.enemies) do try(ent) end
    return best
end

-- Sources ----------------------------------------------------------------------

local function on_hit(h)
    if not S then return end
    local target = type(h.target) == "number" and h.target or nil
    add({ type = "hit", kind = h.kind, amount = h.amount, damage = h.damage_kind,
          by = h.label, local_hero = h.is_local, killed = h.killed or nil,
          enemy = h.is_enemy, target = target and label_of(target, h.is_enemy) or nil })
    local e = target and S.enemies[target]
    if h.killed and e and not e.killed then
        -- Keep watching a moment: its dying state is part of the story.
        e.killed = true
        local session = S
        R.schedule.after(3, function()
            if S == session and S.enemies[target] == e then forget_enemy(e) end
        end)
    end
end

local function scalars(ev, rec, skip)
    for k, v in pairs(ev) do
        if not skip[k] and (type(v) == "number" or type(v) == "string" or type(v) == "boolean") then
            rec[k] = v
        end
    end
    return rec
end

-- Every frame or every mouse move: noise in a hero's story.
local NOISE = { tick = true, ["rsmm:main_tick"] = true, ["input:mouse_move"] = true,
                ["input:drag"] = true,
                ["input:wheel"] = true }
-- Records of one event name per second past which the rest are only counted
-- (an unknown per-frame event must not drown the session). Counted after the
-- filter, and the hero's own events in a bucket of their own: in a crowded
-- fight every enemy's ADD_MODIFIER would otherwise use up the hero's.
local PER_NAME_PER_SEC = 20

local function over_rate(name)
    local sec = math.floor(now())
    local r = S.rate[name]
    if not r or r.sec ~= sec then
        r = { sec = sec, n = 0 }
        S.rate[name] = r
    end
    r.n = r.n + 1
    if r.n <= PER_NAME_PER_SEC then return false end
    S.dropped[name] = (S.dropped[name] or 0) + 1
    return true
end

local SKIP_BUS = { event = true, name = true, source = true, dispatcher = true }
local SKIP_GAME = { event = true }

local function on_event(ev, name)
    if not S or type(ev) ~= "table" then return end
    name = name or ev.event or ""
    if NOISE[name] then return end
    if name:sub(1, 9) ~= "gameplay:" then
        if not over_rate(name) then
            add(scalars(ev, { type = "game", name = name }, SKIP_GAME))
        end
        return
    end
    local bare = name:sub(10)
    local who = label_of(entity_of_dispatcher(ev.dispatcher))
    local keep = who ~= nil
    for _, w in ipairs(ALWAYS) do
        if keep then break end
        keep = bare:find(w, 1, true) ~= nil
    end
    if not keep or over_rate(who == "hero" and name .. " (hero)" or name) then return end
    local rec = scalars(ev, { type = "event", name = bare, entity = who }, SKIP_BUS)
    if ev.u54 then
        -- oCGameEventNetworkModifier (ModifierEvent_Ctor; the offsets
        -- EntityValueStore_ApplyModifierEvent reads): +0x54 stat key, +0x58
        -- modifier id, +0x80 duration f32, +0x84 stack factor f32, +0x90 source.
        local key = tonumber(ev.u54)
        rec.key = key and string.format("0x%08x", key) or nil
        rec.modifier_id = tonumber(ev.u58)
        rec.duration = f32(tonumber(ev.u80))
        rec.stack = f32(tonumber(ev.u84))
        local src = tonumber(ev.u90)
        if src and src ~= 0 then rec.from = label_of(src) or string.format("0x%x", src) end
    end
    add(rec)
end

local function drain_trace()
    if not S then return end
    -- The trace stamps system uptime (GetTickCount64); I.now() counts from the
    -- loader's start. A change is drained after it happened, never before, so
    -- the smallest (now - stamp) seen is the offset between the clocks, to
    -- within a frame once a change is drained promptly. `ms` stays raw, so the
    -- report can realign the whole session with its final offset.
    local t_now = now()
    for _, e in ipairs(R.trace.events()) do
        if e.seq > S.trace_seen and e.ms then
            local off = t_now - e.ms / 1000
            if not S.clock_off or off < S.clock_off then S.clock_off = off end
        end
    end
    for _, e in ipairs(R.trace.events()) do
        if e.seq > S.trace_seen then
            S.trace_seen = e.seq
            local who, part = e.name:match("^(enemy %d+): (.+)$")
            if not who then who, part = e.name:match("^(prop %d+): (.+)$") end
            add({ type = who and "epart" or "part", on = e.on, name = part or e.name,
                  entity = who, ms = e.ms,
                  t = e.ms and S.clock_off and (e.ms / 1000 + S.clock_off) or nil })
        end
    end
end

-- Key presses: the loader's key edge log (I.input_edges), a person's or the
-- agent's, kept for the keys bound to a hero action (Explo::). Read from the
-- native log, so a press made from another mod's Lua state (the agent's, a
-- plan's) is recorded too.
-- The first action bound to a key keeps it: the game binds one pad button to
-- PrimaryAbility and to AlternativeInput (seen 2026-12-17, pad 101), and the
-- hero buttons come first in R.input.actions().
local function input_keys()
    local map = {}
    for _, a in ipairs(R.input and R.input.actions and R.input.actions() or {}) do
        local short = a.action:match("^Explo::(.+)$")
        if short then
            if a.key and a.key ~= 0 and not map[a.key] then map[a.key] = { short, "key" } end
            if a.pad and a.pad ~= 0 and not map[a.pad] then map[a.pad] = { short, "pad" } end
        end
    end
    return map
end

local function drain_input()
    if not (S and S.input_seen and I.input_edges) then return end
    local ok, edges = pcall(I.input_edges, S.input_seen)
    if not ok or type(edges) ~= "table" then return end
    for _, e in ipairs(edges) do
        S.input_seen = math.max(S.input_seen, e.seq)
        local a = S.keys[e.key]
        if not a and now() - S.keys_at > 5 then     -- rebound since the start?
            S.keys, S.keys_at = input_keys(), now()
            a = S.keys[e.key]
        end
        if a then
            add({ type = "input", action = a[1], device = a[2], down = e.down,
                  by = e.ours and "agent" or "player", t = e.t })
        end
    end
end

local function sample_stats()
    if not S then return end
    for name in pairs(R.stat and R.stat.keys or {}) do
        local ok, v = pcall(R.stat.get, name)
        if ok and type(v) == "number" and S.stats[name] ~= v then
            add({ type = "stat", name = name, value = v, was = S.stats[name] })
            S.stats[name] = v
        end
    end
    -- R.hp, not the deprecated R.entity.hp: that one reads dream shards.
    local ok, hp = pcall(R.hp and R.hp.get or function() return nil end)
    if ok and type(hp) == "number" and S.stats["hp"] ~= hp then
        add({ type = "stat", name = "hp", value = hp, was = S.stats["hp"] })
        S.stats["hp"] = hp
    end
end

local function sample_values()
    if not S or #S.value_names == 0 then return end
    -- A slice a second, round robin: each value is an engine evaluation on
    -- the main thread, and 400 of them every second would cost a frame.
    local n = #S.value_names
    for i = 1, math.min(VALUE_SLICE, n) do
        S.value_at = S.value_at % n + 1
        local name = S.value_names[S.value_at]
        local ok, v = pcall(R.entity.part, name)
        if ok and type(v) == "number" and S.values[name] ~= v then
            add({ type = "value", name = name, value = v, was = S.values[name] })
            S.values[name] = v
        end
    end
end

-- The next slice of the hero's parts: watch the named ones and note the value
-- parts. Returns true once every part is read (or none can be).
local function read_parts()
    local r = S.reading
    local parts, n, arr = R.entity._parts(S.hero_ent, r.at, PART_SLICE)
    if parts and r.at > 0 and (n ~= r.n or arr ~= r.arr) then
        -- The hero's parts were rebuilt between two slices: start over.
        local old = {}
        for _, p in ipairs(r.parts) do old[#old + 1] = p.ptr end
        R.trace.remove(old)
        r.at, r.parts, r.values, r.watched = 0, {}, {}, 0
        return false
    end
    if parts then
        local watch = {}
        for _, p in ipairs(parts) do
            r.parts[#r.parts + 1] = p
            if p.name and r.matches(p.name) and r.watched + #watch < R.trace._MAX_WATCH then
                watch[#watch + 1] = p
            end
            if p.name and #r.values < MAX_VALUES and R.rtti.name(p.ptr) == "oCEntityCpntValue" then
                r.values[#r.values + 1] = p.name
            end
        end
        if r.traced then
            local added, err = R.trace.add(watch)
            r.watched, r.why = r.watched + (added or 0), err or r.why
        end
        r.at, r.n, r.arr = r.at + PART_SLICE, n, arr
        if n and r.at < n then return false end
        -- Sampled only now: R.entity.part would read every part for a name it
        -- has no index for.
        R.entity._index_parts(S.hero_ent, r.parts)
        S.value_names = r.values
    else
        r.why = n
    end
    if r.watched == 0 and r.why then
        add({ type = "note", text = "no part trace: " .. tostring(r.why) })
    end
    add({ type = "note", text = ("watching %d hero part(s) and %d value part(s)")
                                :format(r.watched, #S.value_names) })
    S.reading = nil
    return true
end

-- Session ----------------------------------------------------------------------

--- Start a session. opts: `name` (file name, [A-Za-z0-9._-], default a UTC
--- timestamp), `parts` (Lua pattern on the hero's part names; default every
--- named part). Returns the session name, or nil + why. A running session is
--- kept and its name returned. A big hero's parts are all watched about 2 s
--- later, when the "watching ..." note is recorded.
function M.start(opts)
    if S then return S.name end
    opts = opts or {}
    local ent, why = R.entity._hero_entity()
    if not ent then return nil, why end
    S = { name = opts.name or (os.date("!%Y-%m-%d_%H%M%S") .. "_"
                               .. string.format("%03d", math.floor(now() * 1000) % 1000)),
          seq = 0, mem = {}, out = {}, hero_ent = ent, enemies = {}, order = {}, evicted = {},
          enemy_n = 0, prop_n = 0, stats = {}, values = {}, value_names = {}, trace_seen = 0,
          handles = {}, rate = {}, dropped = {}, value_at = 0 }
    local mods = {}
    for _, m in ipairs(R.mods.list() or {}) do
        if m.enabled ~= false then mods[#mods + 1] = { id = m.id, version = m.version } end
    end
    local sha_ok, sha = false, nil
    if I.exe_sha256 then sha_ok, sha = pcall(I.exe_sha256) end
    -- R.hero.name() knows shipped heroes by the events they fire; a custom
    -- hero fires its base's or none, so the template names it instead.
    local hok, hero = pcall(R.hero.name)
    local template = settings_name(ent)
    local stem = template and (template:match("([^\\/]+)$") or template):gsub("%.entity%.ot$", "")
    if not (hok and hero) then hok, hero = stem ~= nil, stem end
    add({ type = "header", format = 1, started = os.date("!%Y-%m-%dT%H:%M:%SZ"),
          -- the loader log's own clock (local time), to cut its slice
          started_local = os.date("%Y-%m-%d %H:%M:%S"),
          exe_sha256 = sha_ok and type(sha) == "string" and sha or nil,
          hero = hok and hero or nil, hero_template = template,
          hero_entity = string.format("0x%x", ent), mods = mods,
          -- this loader records one-frame parts (hit effects, sounds, events)
          pulses = I.trace_pulses ~= nil or nil,
          -- and keeps every press of a hero button (`input` records)
          inputs = I.input_edges ~= nil or nil })
    if I.input_edges and I.input_edges_watch then
        I.input_edges_watch(true)
        local last = I.input_edges(0)
        S.input_seen = #last > 0 and last[#last].seq or 0
        S.keys, S.keys_at = input_keys(), now()
    end
    local traced, terr = R.trace.start(opts.parts, { log = false, parts = {} })
    S.reading = { at = 0, parts = {}, values = {}, watched = 0, why = terr,
                  traced = traced ~= nil, matches = R.trace._matcher(opts.parts) }
    if not read_parts() then
        local h
        h = R.schedule.every_main(PART_EVERY, function()
            if read_parts() then R.schedule.cancel(h) end
        end)
        S.handles[#S.handles + 1] = h
    end
    if R.damage and not damage_hooked then
        damage_hooked = true
        R.damage.on(on_hit, { discarded = true })
    end
    if R.damage then pcall(R.damage.enable) end
    S.events_sub = R.on_match(".", on_event)
    S.handles[#S.handles + 1] = R.schedule.every(FLUSH_EVERY, function()
        drain_trace(); drain_input(); flush()
    end)
    S.handles[#S.handles + 1] = R.schedule.every_main(STAT_EVERY, sample_stats)
    S.handles[#S.handles + 1] = R.schedule.every_main(VALUE_EVERY, sample_values)
    flush()
    R.log("[rsmm.observe] session " .. S.name .. " started: <game>/rsmm/observe/"
          .. S.name .. ".jsonl")
    return S.name
end

--- Stop the session and write what is left. Returns its name.
function M.stop()
    if not S then return nil end
    drain_trace()
    drain_input()
    if S.input_seen and I.input_edges_watch then I.input_edges_watch(false) end
    for name, n in pairs(S.dropped) do
        add({ type = "note", text = ("%d %s event(s) over %d a second were counted, not recorded")
                                    :format(n, name, PER_NAME_PER_SEC) })
    end
    add({ type = "note", text = "session ended" })
    for _, h in ipairs(S.handles) do R.schedule.cancel(h) end
    if S.events_sub then R.off(S.events_sub) end
    R.trace.stop()
    flush()
    local name = S.name
    S = nil
    R.log("[rsmm.observe] session " .. name .. " ended")
    return name
end

--- Records with seq > `since` still in memory (the newest KEEP), oldest first.
function M.take(since)
    if not S then return {} end
    drain_trace()
    since = tonumber(since) or 0
    local out = {}
    for seq = math.max(since + 1, S.seq - KEEP + 1), S.seq do
        out[#out + 1] = S.mem[seq % KEEP]
    end
    return out
end

--- { name, records, enemies } of the running session, or nil.
function M.status()
    if not S then return nil end
    return { name = S.name, records = S.seq, enemies = S.enemy_n }
end

-- RSMM_OBSERVE: in the loader's own state only (one recorder, not one per mod
-- state), a session per run.
function M._auto()
    if not (I.observe_enabled and I.observe_enabled()) then return end
    if not (I.mods_menu_owner and I.mods_menu_owner()) then return end
    R.log("[rsmm.observe] RSMM_OBSERVE is on: every run is recorded to <game>/rsmm/observe/")
    -- Installing the damage hooks takes about 250 ms (2026-12-18): do it while
    -- the game boots, so the first session of a run finds them in place.
    R.on("ready", function() if R.damage then pcall(R.damage.enable) end end)
    local waiting = nil
    local function begin()
        if S or waiting then return end
        -- The hero's entity can lag its capture; retry for up to 15 s.
        local tries = 0
        waiting = R.schedule.every(0.5, function()
            tries = tries + 1
            local ok, why = S ~= nil, nil
            if not ok then ok, why = M.start() end
            if ok or tries >= 30 then
                R.schedule.cancel(waiting)
                waiting = nil
            end
            if not ok and tries >= 30 then
                local permit = R.entity.capture_enabled and R.entity.capture_enabled()
                R.log("[rsmm.observe] no session this run: " .. tostring(why or "no hero")
                      .. (permit == false and " (RSMM_ENABLE_HERO_CAPTURE is off; "
                          .. "`rsmm observe on` sets it)" or " after 15 s"))
            end
        end)
    end
    R.on("hero:captured", begin)
    R.on("run:start", begin)
    R.on("hero:changed", function() M.stop(); begin() end)
    R.on("hero:lost", function() M.stop() end)
    R.on("run:end", function() M.stop() end)
    R.on("exit", function() M.stop() end)
end

return M
end
