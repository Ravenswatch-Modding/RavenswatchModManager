-- R.ui.hud — bars mods draw on the in-run HUD.
--
--     local g = R.ui.hud.gauge{ x = 60, y = 280, w = 300, h = 20,
--                               color = "#3399ff", show_value = true }
--     g:set(15, 30)        -- half full, label "15 / 30"
--     g:hide() g:show() g:remove()
--
-- x, y, w, h are HUD pixels (defaults 60, 280, 300, 20). color is "#rrggbb" or
-- "#rrggbbaa" (default "#3399ff"). The gauge borrows the textures of a gauge already
-- on the HUD.
--
--     local g = R.ui.hud.gauge{ widget = "BLOOD_GAUGE" }
--
-- widget names a gauge the game already shows, such as the one in a life bar the
-- mod emits. The loader drives that gauge's fill instead of building a new one;
-- x, y, w, h are ignored, color is optional (without it the game's colors stay),
-- and the game decides when it is visible until the mod calls hide().
--
--     local t = R.ui.hud.label{ x = 60, y = 240, color = "#ffcc33" }
--     t:set("Fury 3")      -- any text (a number is written as one)
--
-- A label is text on the HUD on its own (the font of a label the HUD shows);
-- x, y default 60, 240, color to the font's own. On an older loader it returns
-- nil + why.
--
-- Outside a run the loader hides every gauge by itself and shows the visible ones
-- again when the HUD updates; Lua does nothing for this. Handle methods use colon
-- syntax. After remove() every method does nothing.
--
-- SOFT FAILURE. On a loader without I.ui_hud_* (or with the feature off),
-- available() is false + why and gauge{} returns nil + why.

local M = {}

local R, I

local NO_NATIVES = "loader has no R.ui.hud natives"

local DEFAULTS = { x = 60, y = 280, w = 300, h = 20 }
local DEFAULT_COLOR = "#3399ff"

local function usable()
    if type(I) ~= "table" or not (I.ui_hud_gauge_new and I.ui_hud_gauge_set
        and I.ui_hud_gauge_visible and I.ui_hud_gauge_remove) then
        return false, NO_NATIVES
    end
    return true
end

--- true, or false + why (no natives, feature off, symbol map mismatch).
function M.available()
    if type(I) ~= "table" or not I.ui_hud_available then return false, NO_NATIVES end
    return I.ui_hud_available()
end

-- "#rrggbb" / "#rrggbbaa" -> r, g, b, a in 0..1; nil if malformed.
local function parse_color(s)
    local hex = s:match("^#(%x%x%x%x%x%x)$") or s:match("^#(%x%x%x%x%x%x%x%x)$")
    if not hex then return nil end
    local function ch(i) return tonumber(hex:sub(i, i + 1), 16) / 255 end
    return ch(1), ch(3), ch(5), (#hex == 8) and ch(7) or 1.0
end

local function fmt_num(n)
    if n == math.floor(n) then return string.format("%.0f", n) end
    return string.format("%.1f", n)
end

local function make_handle(id, show_value, label)
    local removed = false
    local h = {}
    function h:set(cur, max)
        if removed then return end
        if label then
            if type(cur) == "number" then cur = fmt_num(cur) end
            if type(cur) == "string" then I.ui_hud_gauge_set(id, 0, cur) end
            return
        end
        if type(cur) ~= "number" or type(max) ~= "number" then return end
        local fill = 0
        if max > 0 then fill = cur / max end
        local text
        if show_value then text = fmt_num(cur) .. " / " .. fmt_num(max) end
        I.ui_hud_gauge_set(id, fill, text)
    end
    function h:show()
        if removed then return end
        I.ui_hud_gauge_visible(id, true)
    end
    function h:hide()
        if removed then return end
        I.ui_hud_gauge_visible(id, false)
    end
    function h:remove()
        if removed then return end
        removed = true
        I.ui_hud_gauge_remove(id)
    end
    return h
end

--- Draw a gauge. Returns a handle, or nil + why.
function M.gauge(spec)
    if spec == nil then spec = {} end
    if type(spec) ~= "table" then return nil, "spec must be a table" end
    local v = {}
    for _, k in ipairs({ "x", "y", "w", "h" }) do
        local val = spec[k]
        if val == nil then val = DEFAULTS[k] end
        if type(val) ~= "number" or val ~= val then
            return nil, k .. " must be a number"
        end
        v[k] = val
    end
    local widget = spec.widget
    if widget ~= nil and (type(widget) ~= "string" or widget == "") then
        return nil, "widget must be a non-empty string"
    end
    if widget == nil then
        if v.w <= 0 then return nil, "w must be greater than 0" end
        if v.h <= 0 then return nil, "h must be greater than 0" end
    end
    local color = spec.color
    if color == nil and widget == nil then color = DEFAULT_COLOR end
    local r, g, b, a = 0, 0, 0, -1
    if color ~= nil then
        if type(color) ~= "string" then return nil, "color must be a string" end
        r, g, b, a = parse_color(color)
        if not r then return nil, "color must be #rrggbb or #rrggbbaa" end
    end
    if spec.show_value ~= nil and type(spec.show_value) ~= "boolean" then
        return nil, "show_value must be a boolean"
    end
    local ok, why = usable()
    if not ok then return nil, why end
    local id, nwhy = I.ui_hud_gauge_new(math.floor(v.x), math.floor(v.y),
                                        math.floor(v.w), math.floor(v.h),
                                        r, g, b, a, widget)
    if not id then return nil, nwhy end
    return make_handle(id, spec.show_value == true)
end

--- Write text on the HUD. Returns a handle (:set(text), :show, :hide, :remove),
--- or nil + why.
function M.label(spec)
    if spec == nil then spec = {} end
    if type(spec) ~= "table" then return nil, "spec must be a table" end
    local x, y = spec.x or 60, spec.y or 240
    if type(x) ~= "number" or x ~= x then return nil, "x must be a number" end
    if type(y) ~= "number" or y ~= y then return nil, "y must be a number" end
    local r, g, b, a = 0, 0, 0, -1
    if spec.color ~= nil then
        if type(spec.color) ~= "string" then return nil, "color must be a string" end
        r, g, b, a = parse_color(spec.color)
        if not r then return nil, "color must be #rrggbb or #rrggbbaa" end
    end
    local ok, why = usable()
    if not ok then return nil, why end
    local id, nwhy = I.ui_hud_gauge_new(math.floor(x), math.floor(y), 0, 0, r, g, b, a)
    if not id then return nil, nwhy end
    return make_handle(id, false, true)
end

return function(env)
    R, I = env.R, env.I
    return M
end
