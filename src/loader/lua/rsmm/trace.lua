-- R.trace — which of the hero's parts switched on or off, and when.
--
--     R.trace.start("^Kit ")                  -- parts whose name matches a pattern
--     R.trace.start({ "State Power Hunger" }) -- or exact names
--     ... play ...
--     for _, e in ipairs(R.trace.events()) do R.log(e.t, e.on, e.name) end
--     R.trace.stop()
--
-- WHY. "Does the button work" is a question about parts: the press's event
-- fires, the state it runs switches on, the timer ends it. A player could only
-- say what it looked like. This records the parts themselves, so an agent can
-- check a frame hero against what its manifest built (rsmm agent trace).
--
-- HOW. The loader's two component runners (the ones R.ui already detours)
-- compare a WATCHED part's active bit after each call and queue the change
-- natively; this module drains the queue on the tick, so no Lua runs inside
-- the engine's activation. Each Lua state has its own watches and queue.
-- A one-frame event shows as `on` then `off`. A new run builds a new hero,
-- so start again after one.
--
-- Each change is logged as `[rsmm-trace] <seconds> on|off <part>` unless
-- start(..., { log = false }); `t` counts from the first change seen.
return function(env)

local I, R = env.I, env.R

local M = {}
local MAX_WATCH = 4096   -- a frame hero carries ~3500 parts
M._MAX_WATCH = MAX_WATCH
local MAX_KEEP  = 4000   -- events() keeps the newest this many

local _names  = {}       -- watched ptr -> part name
local _events = {}
local _armed, _log, _t0 = false, true, nil
local _seq = 0           -- events ever recorded this trace; events()[i].seq

--- Whether this loader can trace (a DLL older than R.trace cannot).
function M.available()
    return I.trace_watch ~= nil and I.trace_take ~= nil and I.trace_clear ~= nil
end

--- A test of a part name against `filter` (see M.start).
function M._matcher(filter)
    if type(filter) == "table" then
        local exact = {}
        for _, n in ipairs(filter) do exact[n] = true end
        return function(name) return exact[name] == true end
    end
    return function(name) return filter == nil or name:find(filter) ~= nil end
end

--- Watch the hero's parts whose name matches `filter`: a Lua pattern, a list of
--- exact names, or nil for every named part. Clears any earlier trace.
--- opts: `log` (false keeps changes out of the loader log), `parts` (the hero's
--- parts, when the caller reads them itself; R.observe passes none and adds
--- them a slice at a time).
--- Returns how many parts are watched, or nil + why.
function M.start(filter, opts)
    if filter ~= nil and type(filter) ~= "string" and type(filter) ~= "table" then
        error("R.trace.start: filter is a pattern, a list of part names or nil", 2)
    end
    if not M.available() then return nil, "this loader has no trace (update the loader)" end
    local parts, why = opts and opts.parts, nil
    if not parts then parts, why = R.entity._hero_parts() end
    if not parts then return nil, why end
    I.trace_clear()
    _names, _events, _t0, _armed, _seq = {}, {}, nil, false, 0
    local matches = M._matcher(filter)
    local n = 0
    for _, p in ipairs(parts) do
        local name = p.name
        if name and matches(name) then
            local ok, err = I.trace_watch(p.ptr)
            if not ok then
                I.trace_clear()
                return nil, err
            end
            _names[p.ptr] = name
            n = n + 1
            if n >= MAX_WATCH then break end
        end
    end
    _armed = n > 0
    _log = not (opts and opts.log == false)
    return n
end

--- Watch more parts without clearing the ones already watched: `parts` is a
--- list of `{ ptr = <component>, name = <string> }` (R.entity._parts of any
--- entity, filtered by the caller), each recorded as `label .. name`. R.observe
--- uses it for the hero and the enemies it hits. Returns how many were added,
--- and why the last one refused was.
function M.add(parts, label)
    if not M.available() then return nil, "this loader has no trace (update the loader)" end
    local n, why = 0, nil
    for _, p in ipairs(parts) do
        if p.name and not _names[p.ptr] then
            local ok, err = I.trace_watch(p.ptr)
            if ok then
                _names[p.ptr] = (label or "") .. p.name
                n = n + 1
            else
                why = err
            end
        end
    end
    _armed = _armed or n > 0
    return n, why
end

--- Stop watching these component pointers (an entity that died: a part later
--- allocated at the same address must not report under the old name).
function M.remove(ptrs)
    for _, ptr in ipairs(ptrs) do
        if _names[ptr] then
            if I.trace_unwatch then I.trace_unwatch(ptr) end
            _names[ptr] = nil
        end
    end
end

--- Stop tracing. events() keeps what was recorded.
function M.stop()
    if I.trace_clear then I.trace_clear() end
    _armed = false
end

--- Recorded changes, oldest first: `{ seq = <n>, t = <s>, on = <bool>, name = <part> }`.
--- Only the newest MAX_KEEP are kept; `seq` counts from 1 and never shifts, so
--- "what is new since I last looked" is `seq > last`, not an index.
function M.events() return _events end

--- How many parts are watched (0 when stopped or never started).
function M.watching()
    if not _armed then return 0 end
    local n = 0
    for _ in pairs(_names) do n = n + 1 end
    return n
end

function M._poll()
    if not _armed then return end
    local evs, dropped = I.trace_take()
    if dropped and dropped > 0 then
        R.log(("[rsmm-trace] dropped %d change(s): the buffer was full"):format(dropped))
    end
    for _, e in ipairs(evs or {}) do
        _t0 = _t0 or e.ms
        _seq = _seq + 1
        -- `ms` is the raw GetTickCount64 stamp, the clock I.now() reads, so
        -- R.observe lines a change up with everything else it records.
        local rec = { seq = _seq, t = (e.ms - _t0) / 1000, ms = e.ms, on = e.on,
                      name = _names[e.ptr] or ("0x%x"):format(e.ptr) }
        _events[#_events + 1] = rec
        if _log then
            R.log(("[rsmm-trace] %.3f %s %s"):format(rec.t, rec.on and "on " or "off", rec.name))
        end
    end
    -- Trim once per drain: removing the head per event shifts the whole list
    -- each time (a big drain on a full list is millions of moves in one tick).
    local over = #_events - MAX_KEEP
    if over > 0 then
        table.move(_events, over + 1, #_events, 1)
        for i = #_events, MAX_KEEP + 1, -1 do _events[i] = nil end
    end
end

return M
end
