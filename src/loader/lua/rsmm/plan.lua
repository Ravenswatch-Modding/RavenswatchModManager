-- R.plan — play a timed list of presses inside the game, on its main thread.
--
--     R.plan.play({
--         { press = "BasicAttack", hold = 1.5, device = "pad" },
--         { wait = 0.3 },
--         { press = "DashAbility", device = "pad" },        -- while the attack is held
--         { until_part = "^Kit .*Hit", timeout = 2 },       -- a part switched on
--         { reset_cooldown = true },
--         { press = "PrimaryAbility", device = "pad" },
--         { mark = "power pressed" },
--     }, { name = "attack then power" })
--     R.plan.status()  -> { name, state, step, n, t, log = { {step, t, what, ok, why} } }
--     R.plan.stop()
--
-- WHY. An agent that looks, decides and presses through `rsmm agent` takes
-- seconds per press; the game does not wait. So the agent sends the whole plan
-- at once and the loader plays it on the main thread's 20 Hz beat
-- ("rsmm:main_tick"): timings are kept to about 50 ms, and the agent reads
-- what happened afterwards (status here, the observe session for what each
-- press did). The main thread matters: reset_cooldown dispatches an engine
-- event, which must never go out from the background "tick".
--
-- STEPS run in order, each with exactly one action:
--   press = action, hold = s (0..30, default 0 = a tap), device = "pad"|"key"
--       starts the press and goes on at once: the hold runs in the loader, so
--       a later press overlaps it (up to 8 keys at once).
--   wait = s (0..60)            waits that long.
--   until_part = pattern, timeout = s (default 3, up to 60)
--       waits until a traced hero part whose name matches the Lua pattern
--       switches on after the step starts. It reads R.trace, so a trace or an
--       observe recording must be running. On a timeout the plan fails, unless
--       the step has optional = true.
--   reset_cooldown = true | slot  R.ability.reset_cooldown(slot).
--   mark = text                 only a line in the log, with its time.
-- A plan is checked whole before anything is pressed. One plays at a time.
return function(env)

local I, R = env.I, env.R
local M = {}

local MAX_STEPS   = 256
local MAX_INSTANT = 64      -- steps that finish at once, played in one tick
local MAX_LOG     = 512

local _now = function()
    if I and I.now then return I.now() end
    return os.clock()
end

local _plan          -- { name, steps, i, t0, step_t0, seq0, state, log }
local _last          -- the last finished plan, for status()

local function _check(steps)
    if type(steps) ~= "table" or #steps == 0 then
        return "a plan is a non-empty list of steps"
    end
    if #steps > MAX_STEPS then return ("at most %d steps"):format(MAX_STEPS) end
    local ACTIONS = { "press", "wait", "until_part", "reset_cooldown", "mark" }
    local KEYS = { press = true, hold = true, device = true, wait = true, until_part = true,
                   timeout = true, optional = true, reset_cooldown = true, mark = true }
    for i, s in ipairs(steps) do
        local where = "step " .. i
        if type(s) ~= "table" then return where .. ": not a table" end
        for k in pairs(s) do
            if not KEYS[k] then return where .. ": unknown key " .. tostring(k) end
        end
        local n, what = 0, nil
        for _, a in ipairs(ACTIONS) do
            if s[a] ~= nil then n, what = n + 1, a end
        end
        if n ~= 1 then
            return where .. ": give exactly one of " .. table.concat(ACTIONS, ", ")
        end
        if what == "press" then
            if type(s.press) ~= "string" or s.press == "" then
                return where .. ": press is an action name"
            end
            local h = s.hold or 0
            if type(h) ~= "number" or h ~= h or h < 0 or h > 30 then
                return where .. ": hold is 0..30 seconds"
            end
            if s.device ~= nil and s.device ~= "pad" and s.device ~= "key" then
                return where .. ": device is \"pad\" or \"key\""
            end
        elseif what == "wait" then
            local w = s.wait
            if type(w) ~= "number" or w ~= w or w < 0 or w > 60 then
                return where .. ": wait is 0..60 seconds"
            end
        elseif what == "until_part" then
            if type(s.until_part) ~= "string" or s.until_part == "" then
                return where .. ": until_part is a Lua pattern"
            end
            if not pcall(string.find, "", s.until_part) then
                return where .. ": until_part is not a valid Lua pattern"
            end
            local t = s.timeout or 3
            if type(t) ~= "number" or t ~= t or t <= 0 or t > 60 then
                return where .. ": timeout is 0..60 seconds"
            end
        elseif what == "reset_cooldown" then
            local r = s.reset_cooldown
            if r ~= true and type(r) ~= "string" and type(r) ~= "number" then
                return where .. ": reset_cooldown is true or a slot"
            end
        elseif what == "mark" then
            if type(s.mark) ~= "string" then return where .. ": mark is text" end
        end
        if s.hold ~= nil and what ~= "press" then return where .. ": hold goes with press" end
        if s.device ~= nil and what ~= "press" then return where .. ": device goes with press" end
        if s.timeout ~= nil and what ~= "until_part" then
            return where .. ": timeout goes with until_part"
        end
    end
end

local function _log(p, ok, what, why)
    if #p.log >= MAX_LOG then return end
    p.log[#p.log + 1] = { step = p.i, t = _now() - p.t0, what = what, ok = ok, why = why }
end

local function _last_seq()
    local evs = R.trace and R.trace.events and R.trace.events() or {}
    local e = evs[#evs]
    return e and e.seq or 0
end

local function _finish(p, state)
    p.state = state
    _last, _plan = p, nil
end

-- Start step p.i. Returns true when it finished at once.
local function _begin(p)
    local s = p.steps[p.i]
    p.step_t0 = _now()
    if s.press then
        local ok, why = R.input.press(s.press, s.hold or 0, s.device)
        _log(p, ok == true, "press " .. s.press, ok ~= true and tostring(why) or nil)
        if ok ~= true then _finish(p, "failed") end
        return true
    elseif s.reset_cooldown then
        local slot = s.reset_cooldown ~= true and s.reset_cooldown or nil
        local ok = R.ability and R.ability.reset_cooldown and R.ability.reset_cooldown(slot)
        -- A refused reset is logged, not fatal: the next press shows whether
        -- the button was ready.
        _log(p, ok == true, "reset_cooldown", ok ~= true and "the reset was refused" or nil)
        return true
    elseif s.mark then
        _log(p, true, "mark " .. s.mark)
        return true
    elseif s.until_part then
        if not (R.trace and R.trace.watching and (R.trace.watching() or 0) > 0) then
            _log(p, false, "until_part " .. s.until_part,
                 "no trace is running (start one, or record with observe)")
            if not s.optional then _finish(p, "failed") end
            return true
        end
        p.seq0 = _last_seq()
        return false
    end
    return false                              -- wait
end

-- Whether the current (blocking) step is over; logs and fails it on a timeout.
local function _done(p)
    local s = p.steps[p.i]
    local dt = _now() - p.step_t0
    if s.wait then
        if dt >= s.wait then _log(p, true, ("wait %g"):format(s.wait)); return true end
        return false
    end
    local evs = R.trace.events()
    for k = #evs, 1, -1 do
        local e = evs[k]
        if (e.seq or 0) <= p.seq0 then break end
        if e.on and type(e.name) == "string" and e.name:find(s.until_part) then
            _log(p, true, "until_part " .. s.until_part, nil)
            p.log[#p.log].part = e.name
            return true
        end
    end
    if dt >= (s.timeout or 3) then
        _log(p, false, "until_part " .. s.until_part,
             ("no matching part switched on in %g s"):format(s.timeout or 3))
        if not s.optional then _finish(p, "failed") end
        return true
    end
    return false
end

--- Advance the playing plan; called on "rsmm:main_tick" (main thread).
function M._poll()
    local p = _plan
    if not p then return end
    if p.started and not _done(p) then return end
    for _ = 1, MAX_INSTANT do
        if _plan ~= p then return end          -- failed
        if p.started then p.i = p.i + 1 end
        if p.i > #p.steps then _finish(p, "done"); return end
        p.started = true
        if not _begin(p) then return end
    end
end

--- Play `steps`. opts.name labels it. Returns the name, or nil + reason.
function M.play(steps, opts)
    opts = type(opts) == "table" and opts or {}
    if _plan then return nil, "a plan is playing (" .. _plan.name .. "): stop it first" end
    if not (R.input and R.input.press) then return nil, "this SDK has no R.input.press" end
    local bad = _check(steps)
    if bad then return nil, bad end
    local name = type(opts.name) == "string" and opts.name or ("plan " .. tostring(#steps))
    _plan = { name = name, steps = steps, i = 1, t0 = _now(), state = "running", log = {} }
    M._poll()                                  -- the first steps go now, not next frame
    return name
end

--- The playing plan, or the last one: { name, state = "running" | "done" |
--- "failed" | "stopped", step, n, t, log }, or { state = "idle" }.
function M.status()
    local p = _plan or _last
    if not p then return { state = "idle" } end
    return { name = p.name, state = p.state, step = p.i, n = #p.steps,
             t = _now() - p.t0, log = p.log }
end

--- Stop the playing plan. Held presses run out on their own. true if one played.
function M.stop()
    if not _plan then return false end
    _log(_plan, false, "stop", "stopped")
    _finish(_plan, "stopped")
    return true
end

return M
end
