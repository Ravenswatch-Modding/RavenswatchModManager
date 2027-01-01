"""A component's body as named FIELDS, the layer the ability editor edits.

Entity components serialize without field names (the binary serializer passes
a null name to every field call), so names cannot be read out of the exe. What
the exe does give is the ORDER and TYPE of each field: every class's
``Serialize`` (vtable slot 3) is a straight run of typed calls. Reading them
against all 65,226 shipped components (RE 2026-09-25) establishes:

* Every body splits into top-level items: nested objects (a value picker, a
  reference picker, a selector, ...) and the raw primitives between them. For
  the logic classes this shape is identical across the whole corpus (Timer
  1033/1033, Value 8475/8475, Tester 3660/3660, ...), so an item's position IS
  its identity.
* Every body starts with the same 7 bytes from the base class
  (``oCEntityCpntSettings::Serialize`` = FUN_140711650, latest version):
  ``bool +0x81, bool (legacy, discarded), u32 mode +0x84 (0..3), bool +0x32``.

Names below come from the serializer's order plus what the corpus wires into
each slot (a Timer's slot 7 references "... Duration" / "... Delay" /
"... Cooldown" values in 420 of 1033 timers). A name ending in ``?`` is a
reading of that evidence, not a proven meaning. Anything not listed gets a
mechanical name (``ref_3``), so every class is still fully addressable.

Comments naming a field's editor meaning (Random Deviation, On Exit Deactivate,
...) come from an external RE report on exe 2026-10-12 (each class's
Serialize and fire code, checked against the whole corpus). The State lists
were re-checked here in Ghidra; the rest are as reported, not yet re-checked
or seen in game.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field

from . import entity_graph as EG

#: The base-class prefix every component body starts with.
BASE = [("flag_81", "bool"), ("_legacy", "bool"), ("mode", "u32"), ("flag_32", "bool")]

_PRIM = {"bool": 1, "u32": 4, "f32": 4}
BASE_BYTES = sum(_PRIM[k] for _n, k in BASE)

#: class -> fields AFTER the base prefix, in serialized order. Kinds:
#: value (oCEntityCpntValuePicker), ref (oCEntityCpntPicker), obj (any other
#: nested object), bool / u32 / f32 / str (raw primitives), and ``<kind>[]``
#: for a list (u32 count, then that many objects). ``ids`` is a poly-pointer
#: vector: u32 count, then object ids of SUB-OBJECTS owned by this component
#: (id i is ``cf.sections[i + 1]``, past the component range). A third element names an
#: earlier bool the field depends on (``"!broadcast"``: only when it is False),
#: or ``TAIL``: a field a later class version appends, present only in files
#: written at that version (the serializer gates it on the class version).
TAIL = "@tail"

SCHEMAS: dict[str, list[tuple[str, ...]]] = {
    # FUN_14076beb0: seven ref lists (FUN_1402f2740), in serialized order:
    # +0xf8 On Enter Activate, +0x128 On Enter Deactivate, +0x108 On Spawn
    # Activate and +0x118 No Spawn Activate (both deprecated: 0x1407794a0 warns
    # when they are not empty), +0x138 On Exit Activate, +0x148 On Exit
    # Deactivate, +0x158 active while the state is. Runtime 2026-10-12: enter
    # (0x140779a10) deactivates +0x128, activates +0xf8, then +0x108 or +0x118,
    # then +0x158; exit (0x140779af0) deactivates +0x158 and +0x148, then
    # activates +0x138. Former guesses (still accepted, RENAMED): deactivates?,
    # list_2, on_exit?, disables_while_active?, on_enter?.
    # Only one of ``states`` is on at a time: switching one on switches the
    # others off (Wukong's Stance State Machine, 181 shipped).
    "oCEntityCpntStateMachineSettings": [("flag_1", "bool"), ("states", "ref[]")],
    "oCEntityCpntStateSettings": [
        ("activates", "ref[]"), ("on_enter_deactivate", "ref[]"), ("on_spawn_activate", "ref[]"),
        ("no_spawn_activate", "ref[]"), ("on_exit_activate", "ref[]"),
        ("on_exit_deactivate", "ref[]"), ("while_active", "ref[]")],
    # FUN_140781060. With broadcast set the target collector is not written.
    "oCEntityCpntNamedEventSenderSettings": [
        ("event", "str"), ("broadcast", "bool"), ("targets", "obj", "!broadcast"),
        ("flag_1c0", "bool"), ("flag_1c1", "bool"), ("flag_120", "bool"),
        ("payload", "value"), ("flag_1c2", "bool")],
    # FUN_140782200.
    "oCEntityCpntNamedEventListenerSettings": [
        ("event", "str"), ("on_event", "ref"), ("on_event_deactivate", "ref"), ("flag_190", "bool"),
        ("mode_191", "u32")],
    # FUN_14072e2f0 (FUN_14072cac0 in exe 2026-10-12), latest version (class
    # version >= 0x15). placement: 0 World, 1 Attach To Node, 2 Game Ui;
    # launch_direction: a locator whose +Z times launch_speed is the spawned
    # entity's initial velocity (not a target position); global_scene spawns
    # into the UI modal scene.
    "oCEntityCpntEntitySpawnerSettings": [
        ("template", "obj"), ("position", "obj"), ("placement", "u32"),
        ("attach_node?", "ref"), ("transform", "obj"), ("launch_direction", "obj"),
        ("launch_speed", "value"), ("game_ui", "ref"), ("ui_window", "obj"), ("selector", "ref"),
        ("spawner_values", "ref[]"), ("sectorizable", "bool"), ("sectorized", "value"),
        ("global_scene", "bool")],
    # FUN_14075b8e0: mode, entries (FUN_14076f110), two bools, default value.
    "oCEntityCpntValueSelectorSettings": [
        ("mode", "u32"), ("entries", "obj[]"), ("flag_f8", "bool"), ("flag_f9", "bool"),
        ("default", "value")],
    # FUN_14083b040 (class version >= 11): three pickers, a bool, a value, then
    # the attack sub-objects it owns (oCEntityGpnAttackSettings). on_entity_hit
    # fires per new target, on_miss when the first run found nothing, on_update
    # every frame while active; hit_once = each target once per activation;
    # hit_interval in s (0 = again only after leaving and re-entering the zone).
    # A Gpn Attack's third link is a generic On Hit activation, not a Modifier.
    "oCEntityCpntZoneAttackSettings": [
        ("on_entity_hit", "ref"), ("on_miss", "ref"), ("on_update", "ref"), ("hit_once", "bool"),
        ("hit_interval", "value"), ("attacks", "ids")],
    "oCEntityCpntValueSettings": [("value", "value"), ("flag", "bool")],
    # Serialize 0x1407891a0 (exe e04db5c4, every shipped node is version 1.4).
    # transform_mode 0: the parent's transform times `transform`; 1: taken from
    # `locator` (0x140789e40). enabled gates the update (0x14078a080),
    # always_update runs it every frame (0x1407897a0).
    "oCEntityCpnt3dNodeSettings": [
        ("transform_mode", "u32"), ("parent", "obj"), ("transform", "obj"), ("locator", "obj"),
        ("enabled", "value"), ("always_update", "bool")],
    # Serialize 0x140787280 (exe e04db5c4, every shipped one is version 1.20):
    # the 3D node's six fields, then the mesh's. uniform_scale: `scale` sizes
    # every axis, else scale_x/y/z do (0x140788b60). has_color gives the mesh's
    # shader `color` (0x140787ad0). `materials` has one per mesh slot.
    "oCEntityCpnt3dGraphicObjectSettings": [
        ("transform_mode", "u32"), ("parent", "obj"), ("transform", "obj"), ("locator", "obj"),
        ("enabled", "value"), ("always_update", "bool"),
        ("uniform_scale", "bool"), ("has_color", "bool"), ("color", "value"),
        ("shader_params", "ref[]"), ("skeleton", "ref"), ("scale", "value"),
        ("scale_x", "value"), ("scale_y", "value"), ("scale_z", "value"),
        ("mesh_type", "str"), ("mesh", "str"), ("materials", "value[]")],
    # A sound event. Only its volume is named (a decimal value: 1 on 1687 of
    # 1693 shipped events, 0.8 / 0.9 / 5 on a few, one read from a get-value);
    # the rest keep their mechanical names, as `bytes` spans up to the next
    # object, so this tiles every shipped event whatever the unnamed bytes are.
    "oCEntityCpntFModEventSettings": [
        ("obj_2", "obj"), ("bytes_3", "bytes"), ("obj_4", "obj"), ("volume", "value"),
        ("bytes_6", "bytes")],
    # The listener a magical object reacts to a game event with: its settings
    # object (event id, include/exclude flag lists, five bytes) and three
    # reference slots; whichever slot is set is what the event switches on
    # (State / Tester / Dt Resource Gain). Names kept from the generic reading.
    "oCGameEventListenerEntityCpntSettings": [
        ("listener", "obj"), ("ref_3", "ref"), ("ref_4", "ref"), ("ref_5", "ref")],
    # Serialize 0x1407522e0. The entities a collector names, heard for as long
    # as they exist; `while_found` is held on while one is.
    "EntityListenerEntityCpntSettings": [
        ("listened", "obj"), ("template", "obj"), ("node", "obj"), ("while_found", "ref")],
    # Serialize 0x14073eff0. Speeds along the axes of `frame`, metres a second,
    # and turns about them, radians a second.
    "oCEntityCpntBasicMoveSettings": [
        ("speed_z", "value"), ("frame", "obj"), ("speed_x", "value"), ("speed_y", "value"),
        ("angular_speed_x", "value"), ("angular_speed_y", "value"),
        ("angular_speed_z", "value")],
    # Serialize 0x140811fa0. `use_target_position` picks the point over
    # `direction`; `instant` turns at once, past the steering fields. The game
    # never reads value_11 into the steering.
    "oCEntityCpntLookAtSettings": [
        ("turn_entity", "bool"), ("start_orientation", "obj"), ("target_position", "value"),
        ("use_target_position", "value"), ("direction", "value"), ("instant", "value"),
        ("steering_mode", "u32"), ("turn_speed", "value"), ("turn_acceleration", "value"),
        ("slow_down_angle", "value"), ("value_11", "value"), ("stop_at_target", "value"),
        ("use_angle", "bool"), ("angle", "value")],
    # Serialize 0x140741300, 325 shipped parts. Places around `origin`, each
    # activating `on_each`. `shape`: 0 point, 1 circle, 2 line, 3 box, 4 disc
    # (from `inner_radius` out), 5 sphere. `jitter` moves each by a random point
    # of `jitter_shape` (version, kind, its sizes). `facing_mode`: 0 the facing
    # node's z, 1 away from it, 2 and 3 not settled. `order`: 0 first to last,
    # 1 last to first, 2 shuffled. `manual`: another part steps through them.
    "oCEntityCpntSpreadPosSettings": [
        ("world_space", "bool"), ("count", "value"), ("shape", "u32"), ("origin", "obj"),
        ("radius", "value"), ("radius_deviation", "value"), ("angle", "value"),
        ("angle_deviation", "value"), ("jitter", "bool"), ("jitter_shape", "bytes"),
        ("jitter_scale", "value"), ("even", "bool"), ("facing_mode", "u32"),
        ("facing", "obj"), ("facing_sign", "value"), ("facing_jitter_x", "f32"),
        ("facing_jitter_y", "f32"), ("facing_jitter_z", "f32"), ("facing_cone", "f32"),
        ("interval", "value"), ("interval_deviation", "value"), ("on_each", "ref"),
        ("pathfinding", "ref"), ("order", "u32"), ("manual", "bool"), ("cycle", "bool"),
        ("inner_radius", "value"), ("path_from_point", "bool"), ("path_start", "value")],
    # Serialize 0x1408184b0, 5 shipped parts. The place to stand to reach
    # `target_position`: between the distances from the target's edge, along a
    # path. `stop_in_range`: once inside them, the answer is where it stands.
    "oCEntityCpntAttackPosComputerSettings": [
        ("path_update_period", "value"), ("target_position", "value"),
        ("target_radius", "value"), ("stop_in_range", "value"), ("min_distance", "value"),
        ("best_distance", "value"), ("max_distance", "value"), ("pathfinding", "ref")],
    # Serialize 0x1403d1030. One shipped part, Piper's basic attack: `on_tick`
    # fires every `delay` s while `controller`'s button is held, `state` is on
    # throughout, and it ends `release_duration` s after the last tick once let
    # go (never sooner than `delay`).
    "oCDtEntityCpntContinuousAttackSettings": [
        ("controller", "ref"), ("delay", "value"), ("release_duration", "value"),
        ("state", "ref"), ("on_tick", "ref")],
    "oCEntityCpntTimerSettings": [
        ("random_deviation", "value"), ("count", "value"), ("on_tick", "ref"), ("on_end", "ref"),
        ("on_end_deactivate", "ref"), ("paused?", "value"), ("duration", "value"), ("flag", "bool"),
        # Update 6 (2026-10-12): Serialize (0x140728540) gained one more
        # version-gated picker read after the bool.
        ("on_tick_deactivate", "ref", TAIL)],
    # Serialize 0x14077e9d0 (v5) reads on_true +0x198, deactivate_on_false
    # +0x1d8, on_false +0x218, deactivate_on_true +0x258, test +0xf8, then
    # while_true +0x118 and while_false +0x158 (v5+); the runtime link
    # 0x14077f0a0 puts them at +0x78/+0x80/+0x88/+0x90/+0x68/+0x70, and fire
    # 0x14077f470 switches those as named (RE report, exe 2026-10-12).
    # Activation evaluates and, unless the part is one-frame, re-evaluates on
    # an input change; deactivation leaves what it switched as it is.
    "oCEntityCpntTesterSettings": [
        ("on_true", "ref"), ("deactivate_on_false", "ref"), ("on_false", "ref"),
        ("deactivate_on_true", "ref"),
        ("test", "obj"), ("while_true", "ref"), ("while_false", "ref")],
    "oCEntityCpntValueOperationSettings": [
        ("op_type?", "u32"), ("a", "value"), ("op?", "u32"), ("flag?", "u32"), ("b", "value")],
    "oCEntityCpntValueOperationsSettings": [("operations", "obj")],
    # A roll: `on_true` is switched on with probability `chance` (0..1),
    # `on_false` otherwise (often empty). Read off all 56 shipped parts
    # 2026-12-12: Aladdin's "Skill Attack Spawns DS Random" reads its chance
    # per rarity (Legendary 0.7, Epic 0.6) and switches its proc on `on_true`;
    # Fence picks Fence_A or Fence_B at 0.5.
    "oCEntityCpntBasicRandomSettings": [
        ("on_true", "ref"), ("on_false", "ref"), ("chance", "value")],
    "oCEntityCpntRangedRandomSettings": [
        ("int_mode?", "u32"), ("min", "value"), ("max", "value"), ("min_int", "value"),
        ("max_int", "value"), ("flag", "value")],
    "oCEntityCpntModifierSettings": [
        ("modifier_id", "u32"), ("duration", "value"), ("amount", "value"),
        ("targets", "obj"), ("stack_duration_factor", "value"), ("sources?", "obj"),
        ("instance_id", "value"),
        ("apply_to_stats", "bool")],
    "oCEntityCpntGetValueSettings": [
        ("source", "obj"), ("template", "obj"), ("value", "ref"), ("method", "obj")],
    "oCEntityCpntSpawnerValueSettings": [
        ("spawner", "ref"), ("target_value", "ref"), ("value", "value"), ("value_type", "u32"),
        ("template", "obj")],
    "oCEntityCpntSmoothValueSettings": [
        ("source", "value"), ("target", "value"), ("value_type", "u32"), ("speed", "value"),
        ("flag_a", "bool"), ("flag_b", "bool"), ("acceleration", "value"),
        ("braking", "value"), ("value_8", "value"), ("epsilon?", "f32"),
        ("on_change?", "obj"), ("on_changed?", "obj")],
    "UiLayouterEntityCpntSettings": [
        ("count", "value"), ("columns", "value"), ("spawner", "ref"), ("game_ui", "ref"),
        ("frame", "obj"), ("item_size_ref", "obj"),
        ("layout_mode", "u32"), ("vertical_sizing", "u32"), ("horizontal_sizing", "u32"),
        ("flag_344", "bool"), ("resize_frame_width", "bool"), ("resize_frame_height", "bool"),
        ("nav_up?", "obj"), ("nav_down?", "obj"), ("nav_left?", "obj"), ("nav_right?", "obj"),
        ("flag_tail", "bool")],
    "oCDtEntityCpntResourceGainSettings": [
        ("bytes_1", "bytes"), ("value_2", "value"), ("obj_3", "obj"), ("value_4", "value"),
        ("value_5", "value"), ("value_6", "value"), ("value_7", "value"), ("bytes_8", "bytes"),
        ("value_9", "value")],
    # 216 shipped spawn selectors: random? (bool: 0 ordered first-match,
    # 1 weighted random), ref_2 (always none), entries (ids of
    # oCEntitySelectorToSpawnEntrySettings: condition, weight, weak ref).
    "oCEntitySelectorToSpawnEntityCpntSettings": [
        ("random?", "bool"), ("ref_2", "ref"), ("entries", "ids")],
    # A target search (``targeting``). The traverser collects what is inside any
    # of `traversers` (shapes: around, line, cone, box) on one GPN `layer`
    # (0 Default, 0x0F9E2000 Detection, 0x1724391E Detection Heroes, 0x0FF91FC7
    # Power Up, 0x15B5BE15 Interaction, 0x1AFFBE54 Proximity) and passes
    # `testers`. Serialize 0x1407b64c0, 667 shipped parts.
    "oCEntityCpntGpnTraverserSettings": [
        ("common", "obj"), ("layer", "u32"), ("traversers", "ids"), ("testers", "obj")],
    # The computer scores them and holds the best `max_targets` (0: all).
    # main_target_mode: 0 best score, 1 centroid, 2 `main_target_index`.
    # Serialize 0x1407bb4a0, 100 shipped parts.
    "oCEntityCpntGpnTargetComputerSettings": [
        ("origin", "obj"), ("traverser", "ref"), ("while_has_target", "ref"),
        ("max_targets", "value"), ("repeat_targets", "value"), ("main_target_index", "value"),
        ("stickiness", "value"), ("slot_states", "ref[]"), ("scores", "ids"),
        ("main_target_mode", "u32"), ("lock_targets", "value"), ("prune_while_locked", "value"),
        ("on_each_target", "ref"), ("picked_index", "value")],
    # The attack hits target `target_index` of a computer, or every one it holds
    # when negative. Serialize 0x14083b960, 17 shipped parts.
    "oCEntityCpntGpnTargetAttackSettings": [
        ("target_computer", "ref"), ("target_index", "value"), ("damage", "ref"),
        ("on_hit", "ref")],
    # A whole number the three named events move by one or set; clamped to
    # 0..`max`, or wrapped. Serialize 0x14072b1a0, 123 shipped parts.
    "oCEntityCpntCounterSettings": [
        ("wrap", "bool"), ("start", "value"), ("on_full", "ref"), ("on_zero", "ref"),
        ("max", "value"), ("increment_event", "str"), ("decrement_event", "str"),
        ("on_full_method", "obj"), ("on_zero_method", "obj"), ("on_change_method", "obj"),
        ("set_event", "str")],
    # Calls a method of each component it names. Serialize 0x1407832d0, 126
    # shipped parts.
    "ExecutingMethodsEntityCpntSettings": [("methods", "obj[]")],
    # Moves the entities it names to a place. Serialize 0x140819f90, 32 shipped
    # parts. `as_move?` takes a path the game labels "Move Teleport".
    "oCEntityCpntTeleportSettings": [
        ("destination", "obj"), ("teleported", "obj"), ("as_move?", "bool"),
        ("pathfinding", "ref"), ("duration", "value"), ("keep_rotation", "bool")],
    # Serialize 0x140802640, 41 shipped parts, all with the same `filter`:
    # which kinds of ground count, and six area costs of 1.
    "oCEntityCpntPathfindingProfileSettings": [
        ("agent_radius", "value"), ("search_extent", "f32"), ("filter", "bytes")],
    # A ray from `start` to `end`. Serialize 0x1407f4530, 53 shipped parts. That
    # the filter's two u64s are what the ray is and what it meets is a reading.
    "oCEntityCpntCollisionRaycastSettings": [
        ("start", "obj"), ("end", "obj"), ("filter_version", "u32"), ("filter_preset", "u32"),
        ("filter_group?", "u32"), ("filter_group_high?", "u32"), ("filter_mask?", "u32"),
        ("filter_mask_high?", "u32"), ("on_hit", "ref")],
    # Serialize 0x14078de20, 3340 shipped parts. `effects`: the setups it owns
    # (oCEntityCpntFxSetup: what plays, and where). stop_at_once false: switched
    # off, an effect plays its own ending (0x14078f6e0).
    "oCEntityCpntFxSettings": [
        ("effects", "ids"), ("stop_at_once", "value"), ("stop_on_despawn?", "value"),
        ("enabled", "value")],
}

#: Readable names for the positional fields of classes without a SCHEMA, the
#: ones hero mods edit most (#628). A field keeps its positional name
#: (``value_28``), so manifests that use it still build; the readable name is
#: an alias for it wherever a manifest names a field, and what entity-graph
#: shows. Each reading comes from what the shipped corpus links into the slot
#: or holds there (counts over every shipped part of the class, 2026-12-09);
#: ``tests/test_entity_fields.py`` checks every alias names a field of that
#: kind on every shipped part. A slot without clear evidence keeps only its
#: positional name; a name ending in ``?`` is a reading, as in SCHEMAS.
ALIASES: dict[str, dict[str, str]] = {
    # 479 shipped records, one layout.
    # The base class's fields (oCEntityCpntBasicDamageSettings v22, Serialize
    # 0x14081c8f0: value_2..value_26), then the Dt class's (v23, 0x1403cbb50:
    # value_27..bytes_51). Record build 0x1403cd950, hit result 0x1403ce3e0
    # (RE report, exe 2026-10-12).
    "oCDtEntityCpntDamageSettings": {
        "flat_damage": "value_2",       # unused when use_owner_base_damage is on (heroes)
        "pushback_scale": "bytes_3",    # f32 factor on knockback: 100 in 473 records, 0 = none
        "knockback": "value_4",         # push away from the hit; negative pulls (vacuum)
        "pushback_duration": "value_5",  # s; 0 = one impulse
        "pushback_direction_mix": "value_6",  # 0 away from the impact, 1 along the attack
        "full_force_distance": "value_7",   # m: linear falloff to zero_force_distance
        "zero_force_distance": "value_8",
        "impulse_radius": "value_9",    # m, physics impulse on props
        "linear_impulse": "value_10",
        "radial_impulse": "value_11",
        "impulse_rotation?": "bytes_12",    # vec3
        "on_damage_dealt": "ref_13",    # the hit dealt > 0
        "on_kill_or_destroy": "ref_14",  # any target, props too (on_character_killed: characters)
        "only_damage_master": "value_15",  # names from parts that set them
        "network_prediction": "value_16",
        "pull_start_speed": "value_17",  # m/s; the pull_* fields need displacement_mode 1
        "pull_target": "value_18",      # vec3 world point
        "displacement_mode": "bytes_19",  # u32: 0 pushback, 1 pull to target (5 records)
        "pull_max_speed": "value_20",
        "pull_duration": "value_21",
        "pull_acceleration": "value_22",  # 0 = no pull
        "pull_slow_down_distance": "value_23",
        "pull_snap_on_timeout": "value_24",
        "pull_deceleration": "value_25",
        "hit_feedback?": "value_26",    # off on self, over-time, fake and taunt damage
        "stun": "value_27",             # seconds
        "damage_multiplier": "value_28",  # x the owner's base damage (use_owner_base_damage)
        "on_impact_no_effect": "ref_29",  # the target ignores it (invincible / intangible)
        "use_owner_base_damage": "bytes_30",  # u8: damage = owner base x damage_multiplier
        "stagger": "value_31",
        "on_hit": "ref_32",             # every landing on a character
        "on_character_killed": "ref_33",
        "on_non_character_impact": "ref_34",
        "ability_type": "value_35",     # 0 basic .. 6 dash: whose attack power / crit counts
        "debuffs": "bytes_36",          # the statuses a hit puts on (add_subobject)
        "can_crit": "value_37",
        "stopped_by_intangible": "value_38",
        "can_be_blocked": "value_39",
        "interrupts_interaction": "value_40",
        "on_first_hit": "ref_41",       # once per use: the first one it lands on
        "pet_damage": "value_42",       # a kill counts as KilledByPet
        "on_blocked": "ref_43",
        "ignore_invincible": "value_44",
        "ignore_armour": "value_45",
        "ignore_status_effects": "value_46",  # no per-debuff bonus or delayed-damage ratio
        "on_hit_method?": "obj_47",     # empty in every shipped record
        "ignore_shield": "value_48",
        "owner": "obj_49",              # selects the attacker whose stats count
        "delayed_damage_ratio": "value_50",  # share sent to the delayed pool (Kintaro)
        "extra_values": "bytes_51",     # empty in every shipped record
    },
    # 157 shipped controllers. Serialize 0x1402c2650 (v33); the names past the
    # corpus readings are its field order (RE report, exe 2026-10-12).
    "oCDtEntityCpntAbilityControllerSettings": {
        "ability_type": "bytes_1",      # u32 < 10: button, HUD cell, cooldown stat
        "state": "ref_2",               # <- State Secondary Ability x13, ...
        "send_end_event": "value_3",    # bool: an event with the flags as it ends
        "cooldown": "value_4",          # seconds; <- Secondary Ability Cooldown Value
        "freeze_cooldown": "value_5",   # <- Freeze Primary Cooldown Condition
        "duration": "value_6",          # max s, < 0 = none; <- Defensive Ability Duration
        "charges": "value_7",           # max; <- Ultimate Ability Max Charges Counter x32
        "interruptible": "value_8",     # <- Dash Ability Interruptible Condition
        "disable_move": "value_9",      # <- Secondary Ability Disable Hero Move State x6
        "snap_direction": "value_10",   # turn to the direction source on start
        "consume_charge": "value_11",   # spends a charge (and starts the cooldown) at the end
        "ignore_input": "value_12",     # answers no button
        "alternate_input_icons": "bytes_13",  # u32 second button (-1 = Right Stick), icons
        "hold_repeats": "value_14",     # pressed again if still held at the end
        "enabled": "value_15",          # <- Enable Basic Attack Condition x19, ...
        "has_cooldown": "value_16",     # off: no recharge timer, charges only from events
        "background?": "value_17",      # runs beside the current ability, spends nothing
        "desc_format": "value_18",      # <- Primary Ability Desc Format
        "name": "value_19",             # 'Ability_Human_Power_Name'
        "flags": "obj_20",              # custom flags added to the ability's events
        "use_alternate_input": "value_21",  # <- Trait Ability Use Alternate Input Condition
        "show_alternate_glyph": "value_22",
        "skill_controller": "ref_23",   # the talent the ability belongs to
        "has_display_max_cooldown": "bytes_24",
        "display_max_cooldown": "value_25",
        "show_counter": "bytes_26",
        "counter": "value_27",          # int on the HUD cell
        "send_used_event": "value_28",  # ABILITY_USED as it starts
        "can_be_cursed": "value_29",
        "direction_source": "bytes_30",  # u32: 0 move stick?, 1 aim, 2 custom_direction
        "custom_direction": "value_31",
        "stop_on_release": "value_32",
        "finish_when_removed?": "bytes_33",
        "type_from_flags": "value_34",  # cooldown category from `flags`
        "type_label": "value_35",       # the button's HUD / book label
        "on_used": "obj_36",            # method run after the charge / cooldown step
    },
    # 421 shipped talent controllers. Serialize 0x1402e6db0 (v17).
    "oCDtEntityCpntSkillControllerSettings": {
        "hero_controller": "ref_2",
        "state": "ref_3",               # <- Skill Ultimate Power 1 x14, ...
        "skill_type": "bytes_4",        # u32: 0 starter, 1 regular, 2 ultimate, 3 upgrade
        "name": "value_5",
        "icon": "bytes_6",              # 2 strings, then u8 is-quest (29 quest talents)
        "quest_count": "value_7",       # <- Skill Power Quest Proc Counter
        "quest_max": "value_8",         # <- Skill Primary Wolf Quest Objective Count Selector
        "highlight?": "value_9",
        "desc_format": "ref_10",        # <- Skill String Desc ... (String Format)
        "tips": "obj_11",
        "cooldown": "value_12",         # <- Skill Passive Taunt Cooldown Value
        "cooldown_timer": "value_13",   # <- Skill Passive Taunt Cooldown Timer
        "on_rarity_changed": "obj_14",
        "before_upgrade": "obj_15",     # Sandman upgrade, before the rarity changes
        "after_upgrade": "obj_16",
        "on_chosen": "obj_17",          # the player picked it (after `state` is on)
        "locked": "value_18",
        "locked_text": "value_19",
    },
    # 2470 shipped animatics.
    "oCEntityCpntAnimaticSettings": {
        "player": "ref_2",              # <- Main Anim Player x1809
        "root_motion": "value_7",       # <- Ability In Range Root Motion Value Selector x75
        "speed": "value_9",             # <- Basic Attack Speed Modifier Listener x72
    },
    # Character_Common's: one damage record per damage over time it deals.
    "oCDtEntityCpntRemoteDamageOwnerSettings": {
        "ignite": "ref_2", "bleed": "ref_3", "poison": "ref_4", "ignite_explosion": "ref_5",
        "lightning_explode": "ref_6", "lightning_bolt": "ref_7", "rose_seed": "ref_8",
        "rose_seed_2?": "ref_9", "chilled": "ref_10",
    },
    # 14 shipped projectile line-sweep attacks (Romeo's rose, Beowulf's
    # shockwave, Juliet's / Projectile_Model's). `width` proven in
    # docs/_re/kinds/projectiles.md (settings+0x100 -> cpnt+0xe8).
    "oCEntityCpntGpnProjectileAttackSettings": {
        "hit_delay": "value_2",          # s between multi-hits (Piercing Multi Hit Delay)
        "width": "value_3",              # m full sweep width along path
        "damage": "ref_6",               # Dt Damage applied on hit along path
        "on_hit": "ref_7",               # State fired on each path hit
        "on_gpn_collision": "ref_10",    # State fired on GPN (entity) collision
        "on_physic_collision": "ref_11", # State fired on physics/wall collision
        "collision_damage": "ref_12",    # Dt Damage applied on collision
    },
}
_ALIAS_OF = {cls: {v: k for k, v in names.items()} for cls, names in ALIASES.items()}


#: Former names of renamed fields, per class: the names manifests and older
#: code used before each field's meaning was known (RE report on exe
#: 2026-10-12). They still resolve through :func:`canonical`.
RENAMED: dict[str, dict[str, str]] = {
    # The names after value_7 moved with the number of shader parameters.
    "oCEntityCpnt3dNodeSettings": {
        "bytes_1": "transform_mode", "obj_2": "parent", "obj_3": "transform",
        "obj_4": "locator", "value_5": "enabled", "bytes_6": "always_update",
    },
    "EntityListenerEntityCpntSettings": {
        "obj_2": "listened", "obj_3": "template", "obj_4": "node", "ref_5": "while_found",
    },
    "oCEntityCpntBasicMoveSettings": {
        "value_2": "speed_z", "obj_3": "frame", "value_4": "speed_x", "value_5": "speed_y",
        "value_6": "angular_speed_x", "value_7": "angular_speed_y", "value_8": "angular_speed_z",
    },
    "oCEntityCpntLookAtSettings": {
        "bytes_1": "turn_entity", "obj_2": "start_orientation", "value_3": "target_position",
        "value_4": "use_target_position", "value_5": "direction", "value_6": "instant",
        "bytes_7": "steering_mode", "value_8": "turn_speed", "value_9": "turn_acceleration",
        "value_10": "slow_down_angle", "value_12": "stop_at_target", "bytes_13": "use_angle",
        "value_14": "angle",
    },
    "oCEntityCpntAttackPosComputerSettings": {
        "value_2": "path_update_period", "value_3": "target_position",
        "value_4": "target_radius", "value_5": "stop_in_range", "value_6": "min_distance",
        "value_7": "best_distance", "value_8": "max_distance", "ref_9": "pathfinding",
    },
    "oCEntityCpntSpreadPosSettings": {
        "bytes_1": "world_space", "value_2": "count", "bytes_3": "shape", "obj_4": "origin",
        "value_5": "radius", "value_6": "radius_deviation", "value_7": "angle",
        "value_8": "angle_deviation", "value_10": "jitter_scale", "obj_12": "facing",
        "value_13": "facing_sign", "value_15": "interval", "value_16": "interval_deviation",
        "ref_17": "on_each", "ref_18": "pathfinding", "value_20": "inner_radius",
        "bytes_21": "path_from_point", "value_22": "path_start",
    },
    "oCDtEntityCpntContinuousAttackSettings": {
        "ref_2": "controller", "value_3": "delay", "value_4": "release_duration",
        "ref_5": "state", "ref_6": "on_tick",
    },
    "oCEntityCpntBasicRandomSettings": {
        "ref_2": "on_true", "ref_3": "on_false", "value_4": "chance",
    },
    # `bytes_3` was the layer and the id list; only the list was ever edited.
    "oCEntityCpntGpnTraverserSettings": {
        "obj_2": "common", "bytes_3": "traversers", "obj_4": "testers",
    },
    # The numbers after value_8 move with the length of `slot_states`.
    "oCEntityCpntGpnTargetComputerSettings": {
        "obj_2": "origin", "ref_3": "traverser", "ref_4": "while_has_target",
        "value_5": "max_targets", "value_6": "repeat_targets",
        "value_7": "main_target_index", "value_8": "stickiness",
    },
    "oCEntityCpntGpnTargetAttackSettings": {
        "ref_2": "target_computer", "value_3": "target_index", "ref_4": "damage",
        "ref_5": "on_hit",
    },
    # `events` was the alias of `bytes_6`, both names in one span (old_bytes).
    "oCEntityCpntCounterSettings": {
        "bytes_1": "wrap", "value_2": "start", "ref_3": "on_full", "ref_4": "on_zero",
        "value_5": "max", "events": "bytes_6", "obj_7": "on_full_method",
        "obj_8": "on_zero_method", "obj_9": "on_change_method", "bytes_10": "set_event",
    },
    "oCEntityCpntTeleportSettings": {
        "obj_2": "destination", "obj_3": "teleported", "bytes_4": "as_move?",
        "ref_5": "pathfinding", "value_6": "duration", "bytes_7": "keep_rotation",
    },
    "oCEntityCpntPathfindingProfileSettings": {"value_2": "agent_radius"},
    "oCEntityCpntCollisionRaycastSettings": {
        "obj_2": "start", "obj_3": "end", "ref_5": "on_hit",
    },
    "oCEntityCpntFxSettings": {
        "bytes_1": "effects", "value_2": "stop_at_once", "value_3": "stop_on_despawn?",
        "value_4": "enabled",
    },
    "oCEntityCpntStateSettings": {
        "deactivates?": "on_enter_deactivate",
        "list_2": "on_spawn_activate",
        "on_exit?": "no_spawn_activate",
        "disables_while_active?": "on_exit_activate",
        "on_enter?": "on_exit_deactivate",
    },
    "oCEntityCpntNamedEventListenerSettings": {
        "while_state?": "on_event_deactivate",
    },
    "oCEntityCpntEntitySpawnerSettings": {
        "attach_mode?": "placement",
        "target_position?": "launch_direction",
        "speed?": "launch_speed",
        "flag_19f0": "sectorizable",
        "value_19f8": "sectorized",
        "flag_1b8": "global_scene",
    },
    "oCEntityCpntZoneAttackSettings": {
        "ref_1c0": "on_entity_hit",
        "ref_200": "on_miss",
        "ref_180": "on_update",
        "flag_f8": "hit_once",
        "value_100": "hit_interval",
    },
    "oCEntityCpntTimerSettings": {
        "bias?": "random_deviation",
        "state": "on_end_deactivate",
        "ref_tail?": "on_tick_deactivate",
    },
    "oCEntityCpntTesterSettings": {
        "ref_2": "deactivate_on_false",
        "ref_4": "deactivate_on_true",
        "ref_6": "while_true",
        "ref_7": "while_false",
    },
    # Former readable aliases (#636) the field order corrected.
    "oCDtEntityCpntDamageSettings": {
        "base_damage": "value_2",
        "damage": "value_28",
        "on_kill": "ref_33",
    },
    "oCDtEntityCpntAbilityControllerSettings": {
        "snap_direction?": "value_10",
        "has_cooldown?": "value_16",
        "alternate_input": "value_21",
    },
    "oCEntityCpntModifierSettings": {
        "value_4": "stack_duration_factor",
        "id": "instance_id",
        "flag": "apply_to_stats",
    },
}


def canonical(cls: str, name: str) -> str:
    """``name`` (a field, maybe with ``[i]`` after it) as the field is called
    now: a readable alias of class ``cls`` becomes the positional name it
    stands for (ALIASES), a former name its new one (RENAMED)."""
    base, sep, rest = name.partition("[")
    base = ALIASES.get(cls, {}).get(base, base)
    return RENAMED.get(cls, {}).get(base, base) + sep + rest


def readable(cls: str, name: str) -> str:
    """The readable alias of positional field ``name``, or ``name``."""
    return _ALIAS_OF.get(cls, {}).get(name, name)


def named(c: EG.Component, name: str) -> Field | None:
    """``c``'s field ``name`` (no ``[i]`` after it): what it is called now, a
    readable alias, a former name (RENAMED), or the positional name it had
    before its class got a schema. None when it has no such field.

    A table cannot hold every positional name, since a list ahead of a field
    moves its number from part to part. So the part is read the old way too,
    and the name means the field on the same bytes, which can be one item of a
    list (``materials[0]``). Bytes that are now several fields name none of
    them, and neither do bytes that are now a piece of one."""
    fs = fields(c)
    want = canonical(c.cls, name)
    f = next((x for x in fs if x.name == want), None)
    if f is not None or c.cls not in SCHEMAS or not _POSITIONAL.fullmatch(name):
        return f
    old = next((x for x in _generic(c, _items(c)) if x.name == name), None)
    return old and next((x for top in fs for x in (top, *top.items)
                         if (x.offset, x.size) == (old.offset, old.size)), None)


def old_bytes(c: EG.Component, name: str) -> Field | None:
    """The span of undecoded bytes ``name`` (``bytes_6``) was before ``c``'s
    class got a schema, whatever it holds now: one field, or several in a row.
    None when ``name`` is no such name, or is what a field is called now."""
    if c.cls not in SCHEMAS:
        return None
    former = RENAMED.get(c.cls, {}).get(name, "")
    if former.startswith("bytes_"):                 # a readable alias of the span
        name = former
    if not re.fullmatch(r"bytes_\d+", name):
        return None
    fs = {f.name: f for f in fields(c)}
    if name in fs:
        return None
    old = next((f for f in _generic(c, _items(c)) if f.name == name), None)
    if old is None:
        return None
    cur = fs.get(canonical(c.cls, name))
    return cur if cur is not None and (cur.offset, cur.size) == (old.offset, old.size) else old


#: The names :func:`_generic` makes up.
_POSITIONAL = re.compile(r"(value|ref|obj|bytes)_\d+")


_OBJ_KIND = {"oCEntityCpntValuePicker": "value", "oCEntityCpntPicker": "ref"}


@dataclass
class Field:
    name: str
    kind: str                   # value | ref | obj | bool | u32 | f32 | bytes
    offset: int                 # within the component body
    size: int
    text: str                   # human reading of the value
    cls: str = ""               # the nested object's class, for value/ref/obj
    items: list[Field] = field(default_factory=list)   # a list field's elements


def _items(c: EG.Component) -> list[tuple[str, int, int, str]]:
    """Top-level ``(kind, offset, end, class)``: 'raw' spans and nested objects."""
    b, out, depth, i, raw = c.body, [], 0, 0, 0
    start, cls = 0, ""
    while i < len(b):
        if b[i:i + 4] == EG._BEGIN and i + 8 <= len(b):
            if depth == 0:
                if i > raw:
                    out.append(("raw", raw, i, ""))
                ci = struct.unpack_from("<I", b, i + 4)[0]
                start, cls = i, c.classes[ci] if ci < len(c.classes) else f"#{ci}"
            depth += 1
            i += 8
            continue
        if b[i:i + 4] == EG._END and depth > 0:
            depth -= 1
            i += 4
            if depth == 0:
                out.append(("obj", start, i, cls))
                raw = i
            continue
        i += 1
    if raw < len(b):
        out.append(("raw", raw, len(b), ""))
    return out


def _object_text(c: EG.Component, start: int, end: int) -> str:
    sub = EG.Component(0, c.cls, "", "", b"", None, body=c.body[start:end], classes=c.classes)
    toks = EG.tokens(sub)
    refs = [t.text for t in toks if t.kind == "ref" and t.text != "(none)"]
    vals = [t.text for t in toks if t.kind == "value"]
    strs = [repr(t.text) for t in toks if t.kind == "string"]
    parts = vals + [f"<- {r}" for r in refs] + strs
    return "  ".join(parts) if parts else "(none)"


def _prim_text(kind: str, raw: bytes) -> str:
    if kind == "bool":
        return str(bool(raw[0]))
    if kind == "f32":
        return f"{struct.unpack('<f', raw)[0]:g}"
    return str(struct.unpack("<I", raw)[0])


def fields(c: EG.Component) -> list[Field]:
    """``c.body`` as named fields. Uses the class schema when it tiles the body
    exactly, and mechanical names (``value_2``, ``bytes_5``) otherwise — so the
    result always covers every byte, in order."""
    items = _items(c)
    named = _apply(c, items, BASE + SCHEMAS.get(c.cls, [])) if c.cls in SCHEMAS else None
    return named if named is not None else _generic(c, items)


def _apply(c: EG.Component, items, spec) -> list[Field] | None:
    """The body read by ``spec``, or None when the spec does not tile it."""
    objs = {start: (end, cls) for kind, start, end, cls in items if kind == "obj"}
    starts = sorted(objs)
    b, at, out = c.body, 0, []

    def obj_field(name: str, want: str) -> Field | None:
        if at not in objs:
            return None
        end, cls = objs[at]
        got = _OBJ_KIND.get(cls, "obj")
        if want != got:
            return None
        return Field(name, got, at, end - at, _object_text(c, at, end), cls)

    for entry in spec:
        name, want = entry[0], entry[1]
        if len(entry) > 2 and entry[2] == TAIL:     # a later class version's field
            if at == len(b):
                continue
        elif len(entry) > 2:                       # present only when a bool says so
            flag = entry[2].lstrip("!")
            seen = next((f.text for f in out if f.name == flag), None)
            if (seen == "True") == entry[2].startswith("!"):
                continue
        if want == "ids":                          # u32 count, then count object ids
            nxt = next((s for s in starts if s >= at), len(b))
            if at + 4 > nxt:
                return None
            n = struct.unpack_from("<I", b, at)[0]
            if at + 4 + 4 * n > nxt:
                return None
            ids = struct.unpack_from(f"<{n}I", b, at + 4)
            out.append(Field(name, "ids", at, 4 + 4 * n, " ".join(f"#{i}" for i in ids)))
            at += 4 + 4 * n
        elif want == "str":
            if at + 4 > len(b) or at in objs:
                return None
            n = struct.unpack_from("<I", b, at)[0]
            nxt = next((s for s in starts if s >= at), len(b))
            if at + 4 + n > nxt:
                return None
            out.append(Field(name, "str", at, 4 + n, b[at + 4:at + 4 + n].decode("latin-1")))
            at += 4 + n
        elif want in _PRIM:
            n = _PRIM[want]
            nxt = next((s for s in starts if s >= at), len(b))
            if at + n > nxt:                       # would run into an object
                return None
            out.append(Field(name, want, at, n, _prim_text(want, b[at:at + n])))
            at += n
        elif want == "bytes":
            nxt = next((s for s in starts if s >= at), len(b))
            n = nxt - at
            if n <= 0:
                return None
            out.append(Field(name, "bytes", at, n, b[at:at + n].hex(" ")))
            at += n
        elif want.endswith("[]"):                  # u32 count, then count objects
            if at + 4 > len(b) or at in objs:
                return None
            start, count = at, struct.unpack_from("<I", b, at)[0]
            at += 4
            elems = []
            for k in range(count):
                f = obj_field(f"{name}[{k}]", want[:-2])
                if f is None:
                    return None
                elems.append(f)
                at += f.size
            text = "  |  ".join(e.text for e in elems) if elems else "(empty)"
            out.append(Field(name, want, start, at - start, text, items=elems))
        else:
            f = obj_field(name, want)
            if f is None:
                return None
            out.append(f)
            at += f.size
    return out if at == len(b) else None


def _generic(c: EG.Component, items) -> list[Field]:
    out: list[Field] = []
    for k, (kind, start, end, cls) in enumerate(items, 1):
        if kind == "obj":
            got = _OBJ_KIND.get(cls, "obj")
            out.append(Field(f"{got}_{k}", got, start, end - start,
                             _object_text(c, start, end), cls))
            continue
        at = start
        if start == 0 and end >= BASE_BYTES:
            for name, want in BASE:
                n = _PRIM[want]
                out.append(Field(name, want, at, n, _prim_text(want, c.body[at:at + n])))
                at += n
        if at < end:
            out.append(Field(f"bytes_{k}", "bytes", at, end - at, c.body[at:end].hex(" ")))
    return out

