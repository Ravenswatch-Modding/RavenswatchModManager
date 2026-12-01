-- R.hero.on_random_pick: opt in to choosing a selectable hero when the
-- local player confirms Random. Only hero folder names cross the mod API.
return function(env)
    local R, I, ptr, hero_folder = env.R, env.I, env.R.ptr, env.hero_folder
    local supported_builds = {
        ["2a88a3bd564781935a3158154cf5f8f697b56d85d9c2b79ba5ef92cf960d68ef"] = true, -- Nov 17
        ["e04db5c457dd301016e2f22d18bd780b368ae9e3a34653fa363457b42dd17a68"] = true, -- Nov 23
    }

    local function entry(array, slot)
        return I.read_u64(array + slot * 8)
    end

    local function candidates(grid, random)
        local portraits = I.read_u64(grid + 0x1f0)
        local components = I.read_u64(grid + 0x1e0)
        local defs = I.read_u64(grid + 0x200)
        local count = I.read_u32(grid + 0x208)
        if not (ptr.plausible(portraits) and ptr.plausible(components) and ptr.plausible(defs)
                and count and count >= 1 and count <= 64
                and (I.read_u32(grid + 0x1f8) or 0) >= count + 1
                and (I.read_u32(grid + 0x1e8) or 0) >= count + 1
                and entry(portraits, 0) == random) then
            return nil
        end
        local names, by_name = {}, {}
        for slot = 1, count do
            local portrait = entry(portraits, slot)
            local component = entry(components, slot)
            if ptr.has_vtable(portrait) and ptr.has_vtable(component) then
                local flags = I.read_u8(component + 0x64)
                local holder = I.read_u64(portrait + 0x238)
                local def = entry(defs, slot - 1)
                if flags and (flags & 8) == 0 and ptr.has_vtable(holder)
                        and ptr.has_vtable(def) and I.read_u64(holder + 0x78) == def then
                    local name = hero_folder(def)
                    if name and not by_name[name] then
                        names[#names + 1] = name
                        by_name[name] = portrait
                    end
                end
            end
        end
        return names, by_name
    end


    function R.hero.on_random_pick(choose)
        if type(choose) ~= "function" then return false, "expected a chooser function" end
        local build = I.exe_sha256 and I.exe_sha256()
        if type(build) ~= "string" or not supported_builds[build:lower()] then
            return false, "unverified hero-select layout"
        end
        local target = R.engine.resolve("HeroSelect_PortraitPicked")
        if not target or target == 0 then return false, "portrait handler unavailable" end
        local ok, slot, reason = pcall(R.hook, target, "vpp", function(grid, clicked, original)
            if not ptr.plausible(grid) or not ptr.plausible(clicked)
                    or I.read_u64(grid + 0x198) ~= clicked then
                original(grid, clicked)
                return 0
            end
            local names, offered = candidates(grid, clicked)
            if not names then
                original(grid, clicked)
                return 0
            end
            local success, choice = pcall(choose, names)
            if not success then
                R.log("[rsmm.hero] Random chooser failed: " .. tostring(choice))
            elseif type(choice) == "string" and offered[choice] then
                -- A mod callback may change selection state. Validate again
                -- before handing a portrait pointer back to the original.
                if I.read_u64(grid + 0x198) == clicked then
                    local _, current = candidates(grid, clicked)
                    if current and current[choice] == offered[choice] then original(grid, current[choice]) end
                end
            end
            return 0
        end)
        if not ok then return false, tostring(slot) end
        if slot == nil then return false, reason or "could not register chooser" end
        return true
    end
end
