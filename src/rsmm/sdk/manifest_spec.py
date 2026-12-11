"""What a `manifest.toml` may contain — the one list lint, the SDK and the
editor schema all check against.

Every key here is one some reader actually consumes. The reason this module
exists is the opposite case: a key NOTHING reads. A misspelled `valeu = 10` in a
stat patch, or `colour = "red"` on an enemy, used to parse, lint clean, install,
and change nothing, because each consumer only ever `.get()`s the keys it knows.
The mod was "installed" and did nothing, and nothing said why. So:

* :func:`rsmm.sdk.content.ContentRegistry.register` refuses an unknown content
  field (the SDK and `rsmm apply` both register through it);
* `rsmm lint` reports unknown keys in `[mod]`, `[[patch]]` and `[[content]]`,
  with the nearest valid name;
* :func:`json_schema` renders the same lists for editors (`rsmm docs-gen`
  writes it to the docs site), so the typo is underlined as it is typed.

Only TOP-LEVEL keys are listed. A nested table (`[content.transform]`,
`[content.kinds.Camp]`) belongs to its parent field and is validated by the
kind that reads it.

`tests/test_manifest_spec.py` keeps this honest in both directions: every
literal key a kind module reads must be declared here, and every key declared
here must be read somewhere, so a field cannot be added to a kind (or removed
from it) without this list following.
"""

from __future__ import annotations

import difflib

# The mod manifest SDK generation, independent of the Python API version.
SDK_MAJOR = 3
SDK_RANGE = f">={SDK_MAJOR}.0,<{SDK_MAJOR + 1}"

#: Keys every `[[content]]` block may carry, whatever its kind. `when` names a
#: bool config field; the registry skips the block while it is off.
CONTENT_COMMON: frozenset[str] = frozenset({"kind", "id", "schema_version", "when"})

#: Top-level fields each content kind reads, beyond :data:`CONTENT_COMMON`.
#: Modes are unioned: a kind that also checks per-mode (enemy, item ban,
#: boss, shop) still raises its own, more specific error at emit.
CONTENT_FIELDS: dict[str, frozenset[str]] = {
    "item": frozenset({
        "mode", "base", "name", "display_name", "description", "rarity", "icon",
        "value_patches", "unique_identity", "stats", "super_description", "steps",
        "super_effect", "super_effects", "effect", "effects",
        "items",                                # mode = "ban"
    }),
    "enemy": frozenset({
        # mode = "clone"
        "base", "name", "display_name", "tribe", "flags", "add_flags",
        "power", "weight", "entity", "ai", "reskin",
        # mode = "override"
        "mode", "pools", "enemies", "exclude", "mix", "seed", "cross_biome",
        "imports", "repoint_pools", "casts",
    }),
    "boss": frozenset({"base", "becomes", "name"}),
    "map": frozenset({"base", "chapter", "tribe", "pool", "tilegen", "place", "place_links",
                      "terrain",
                      "blank", "objects", "scenery", "surfaces", "minimap", "tiling"}),
    "hero": frozenset({
        "base", "name", "description", "model", "transform", "albedo", "mra",
        "normal", "portrait", "own_entity", "weapons", "animations", "outfits",
        "values", "references", "abilities", "skills",
        "placeholder", "memoirs", "effects", "hide", "attacks", "kit",
        "borrow", "materials", "talents", "frame",
    }),
    "ability": frozenset({"hero", "abilities"}),
    "entity": frozenset({"entity", "steps"}),
    "talent": frozenset({
        "hero", "file", "value_patches", "int_patches", "union_patches",
        "rewires", "clone_nodes", "stats", "add_stats", "rebuild", "include", "scale",
        "on_hit",
        # mode = "ban": keep `talents` out of every offer (engine.talent_bans)
        "mode", "talents",
    }),
    "skill": frozenset({
        "mode", "hero", "source", "controller", "name", "display_name",
        "description", "icon",
    }),
    "modifier": frozenset({"base", "name", "description", "effect"}),
    "challenge": frozenset({"base", "name", "modifiers"}),
    "game_mode": frozenset({"base", "chapters"}),
    "reward": frozenset({"base", "counts", "ban"}),
    "melody": frozenset({"base", "effect", "exclude"}),
    "poi": frozenset({
        "base", "chapters", "copies", "icon", "icon_source", "kinds",
        "own_level", "places", "prop", "replace_base", "swaps", "weight", "clear",
        "terrain", "terrain_size", "level_values", "render_ambient", "move",
        "needs", "subtile", "teleporters", "flags",
    }),
    "mesh": frozenset({"target", "model", "transform"}),
    "ingredient": frozenset({"name", "base", "icon", "pickups", "delivery"}),
    "animation": frozenset({"target", "source", "clip", "strict"}),
    "tilegen": frozenset({"chapter", "kinds", "quotas", "slots", "fill",
                          "remove_slots", "add_slots", "add_quotas", "add_kinds"}),
    "shop": frozenset({"prices", "price_scale", "offers", "slots", "config"}),
    "scenery": frozenset({"chapter", "level", "moves", "removes", "adds"}),
    "skin": frozenset({"hero", "skins"}),
    "sound": frozenset({"sounds", "adds"}),
    "status": frozenset({"name", "look", "hidden", "icon", "value", "combine",
                         "hud_combine", "reapply", "max_stacks", "effects", "fx"}),
}

#: Editor hints for `[[content]]` fields: kind -> field -> (JSON type or None,
#: description). Fields not listed render as `{}`. Taken from each kind's
#: module docstring; only the `hero` kind is filled so far.
_CLONE = " Applies to a hero with `base`; a frame hero uses `frame` keys instead."
CONTENT_FIELD_DOCS: dict[str, dict[str, tuple[str | None, str]]] = {
    "hero": {
        "base": ("string", "A shipped hero to clone, e.g. Piper. A paid DLC hero is refused."),
        "name": ("string", "Name shown on the select screen."),
        "description": ("string", "Description shown on the select screen."),
        "model": ("string", "A .glb rigged to the base's skeleton, cooked as the hero's body. "
                            "Start from `rsmm export-character <Base>`."),
        "transform": ("object", "How `model` is cooked, with the keys a mesh block's "
                                "`transform` takes (skin, submeshes, fit, scale, bones). "
                                "Defaults to { skin = \"gltf\", submeshes = \"map\" }."
                                + _CLONE),
        "albedo": ("string", "PNG for the body material. A map left out keeps the base's."),
        "mra": ("string", "PNG for the body material. A map left out keeps the base's."),
        "normal": ("string", "PNG for the body material. A map left out keeps the base's."),
        "portrait": ("string", "PNG for the select-screen and in-run portraits. "
                               "A new-name UI texture once hung level load."),
        "weapons": ("object", "A weapon of the hero's own, by graphic object label, "
                              "with model, albedo, mra and normal."),
        "frame": (None, "Writes the hero from scratch: true or a table of rig, mesh, "
                        "material, slots and more. Not with kit, abilities, attacks "
                        "or talents on a hero with `base`."),
        "materials": ("object", "Retextures any material the hero's own entities use, "
                                "by file stem or full ref."),
        "animations": ("object", "Swaps a base clip for a glb; only this hero's entities "
                                 "point at it."),
        "outfits": ("array", "More skins, each with name, model and body maps, after Default."),
        "values": ("object", "Sets the hero's numbers by the labels "
                             "`rsmm export-character <Base> --list-values` prints." + _CLONE),
        "abilities": ("array", "Copies, sets and relinks ability parts, using the names "
                               "`rsmm entity-graph <Base>` prints. An edit that leaves a "
                               "link bound to nothing is refused." + _CLONE),
        "kit": ("object", "Builds abilities per slot (attack, power, special, defense, "
                          "ultimate, ultimate2, trait, dash). A slot can fire an entity, "
                          "be turned off, or run a new ability made of blocks." + _CLONE),
        "talents": (None, "Rebuilds the clone's talent slots." + _CLONE),
        "skills": ("object", "Renames talent and ability cards and rewrites their text, "
                             "e.g. `[content.skills.\"Ability Power\"]` with `name` and "
                             "`description`." + _CLONE),
        "borrow": ("array", "Shipped files the clone must preload when an `abilities` edit "
                            "reaches into another hero." + _CLONE),
        "placeholder": ("string", "One PNG painted over every piece of art the hero still "
                                  "borrows from the base."),
        "memoirs": ("array", "The book's story pages, each with title and text."),
        "attacks": ("array", "Attacks of the hero's own, each replacing an ability slot."),
        "effects": ("object", "Recolours the hero's particle effects with a tint."),
        "hide": ("array", "Meshes the hero does not have, by name or full path."),
        "references": ("object", "Swaps any string the hero's entities name, in them only."),
        "own_entity": ("boolean", "Gives the hero its own gameplay entity."),
    },
}

#: `[[patch]]` kinds: required and optional top-level keys (besides `kind`).
#: A `stat` patch's settable fields depend on the value it names — `value` for
#: globals and modifiers, `min`/`max` for camp difficulty bands — so lint
#: narrows `STAT_VALUE_FIELDS` per name against the stat catalog.
STAT_VALUE_FIELDS: frozenset[str] = frozenset({"value", "min", "max"})
PATCH_FIELDS: dict[str, dict[str, frozenset[str]]] = {
    "stat": {"required": frozenset({"name"}), "optional": STAT_VALUE_FIELDS},
    "texture": {"required": frozenset({"target", "donor"}), "optional": frozenset()},
    "ot": {"required": frozenset({"selector", "field", "value"}),
           "optional": frozenset({"file", "selector_field"})},
}

#: `[mod]` keys some reader consumes (apply, the dependency graph, the store,
#: the desktop app). Unknown keys here are a lint WARNING, not an error: the
#: table is read by more tools than any other, so a key missing from this list
#: is likelier than for content.
MOD_FIELDS: dict[str, str] = {
    "id": "Mod id — the folder name under mods/.",
    "name": "Display name.",
    "version": "Semantic version, e.g. 1.2.0.",
    "author": "Who made it.",
    "enabled": "Whether `rsmm apply` installs it.",
    "sdk_version": "SDK range this mod was written against, e.g. \">=3.0,<4\".",
    "experimental": "Opt in to content kinds not yet confirmed in game.",
    "summary": "One-line tagline for the store (≤512 chars).",
    "description": "Long description for the store (≤8192 chars).",
    "license": "SPDX id or licence name.",
    "repo_url": "Source repository URL.",
    "homepage_url": "Homepage URL.",
    "tags": "Store discovery tags (≤16, each ≤32 chars).",
    "game_build": "Game build this mod needs.",
    "min_loader": "Oldest loader version this mod works with (e.g. 58 or \">=58\"); "
                  "checked at apply like [requires] loader.",
    "load_order": "Lower loads first (default 100); later wins a conflict.",
    "priority": "Tie-breaker within one load_order.",
    "requires": "Mods that must be installed: [\"other-mod >=1.0\"].",
    "recommends": "Mods worth installing alongside.",
    "suggests": "Mods that go well with this one.",
    "conflicts": "Mods that must not be enabled with this one.",
    "replaces": "Mod ids this one supersedes.",
    "multiplayer_scope": "cosmetic | deterministic-shared | host-authoritative | local-only.",
    "loader_flags": "Loader features this mod needs switched on while it is enabled, "
                    "e.g. [\"RSMM_ENABLE_HERO_CAPTURE\"] for R.entity/R.stat/R.camera.",
    "restore_options": "Game options this mod pins with R.options.set; rsmm clears them "
                       "from GameSettings.ini when the mod is disabled or uninstalled, "
                       "e.g. [\"Forced seed\", \"Dev\"].",
}

def _option_names() -> frozenset[str]:
    from rsmm.engine.game_settings import OPTION_NAMES
    return OPTION_NAMES


#: Top-level tables a manifest may contain.
TOP_LEVEL: frozenset[str] = frozenset({
    "mod", "content", "patch", "overlay", "experiment", "config", "provides",
    "requires", "include",
})


def content_fields(kind: str) -> frozenset[str] | None:
    """Every key a `[[content]]` block of ``kind`` may carry, or None for an
    unknown kind."""
    fields = CONTENT_FIELDS.get(kind)
    return None if fields is None else fields | CONTENT_COMMON


def unknown_keys(keys, allowed) -> list[tuple[str, str | None]]:
    """``(key, nearest valid key or None)`` for each key not in ``allowed``."""
    allowed = sorted(allowed)
    out = []
    for k in sorted(set(keys) - set(allowed)):
        near = difflib.get_close_matches(k, allowed, n=1, cutoff=0.6)
        out.append((k, near[0] if near else None))
    return out


def describe_unknown(found: list[tuple[str, str | None]]) -> str:
    """``"colour (did you mean 'color'?), foo"`` for an error message."""
    return ", ".join(f"{k} (did you mean {near!r}?)" if near else k
                     for k, near in found)


SCHEMA_URL = "https://docs.rsmm.me/manifest.schema.json"


def json_schema() -> dict:
    """JSON Schema (draft-07) for `manifest.toml`, for TOML editor support
    (Taplo / Even Better TOML: put ``#:schema <SCHEMA_URL>`` on line 1).

    Unknown keys are rejected in `[[content]]` and `[[patch]]` — the same rule
    `rsmm lint` and the SDK apply — and flagged in `[mod]`.
    """
    def keys(names) -> dict:
        return {k: {} for k in sorted(names)}

    def content_props(kind: str) -> dict:
        docs = CONTENT_FIELD_DOCS.get(kind, {})
        out = keys(content_fields(kind))
        for name, (typ, desc) in docs.items():
            out[name] = {"description": desc, **({"type": typ} if typ else {})}
        return out

    content_branches = []
    for kind in sorted(CONTENT_FIELDS):
        # A `status` is declared by `name`; every other kind by `id`.
        content_branches.append({
            "if": {"properties": {"kind": {"const": kind}}, "required": ["kind"]},
            "then": {"properties": content_props(kind),
                     "required": ["name"] if kind == "status" else ["id"],
                     "additionalProperties": False},
        })
    patch_branches = []
    for kind in sorted(PATCH_FIELDS):
        spec = PATCH_FIELDS[kind]
        patch_branches.append({
            "if": {"properties": {"kind": {"const": kind}}, "required": ["kind"]},
            "then": {"properties": keys(spec["required"] | spec["optional"] | {"kind"}),
                     "required": sorted(spec["required"]),
                     "additionalProperties": False},
        })

    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "$id": SCHEMA_URL,
        "title": "RSMM mod manifest",
        "description": "manifest.toml of a Ravenswatch Mod Manager mod. "
                       "Generated by `rsmm docs-gen` from rsmm.sdk.manifest_spec.",
        "type": "object",
        "properties": {
            "include": {
                "type": "array",
                "items": {"type": "string", "pattern": r"\.toml$"},
                "uniqueItems": True,
                "description": "Ordered mod-relative TOML files containing [[content]] "
                               "and/or [[patch]]. No globs or recursive includes. "
                               "Declare before [mod].",
            },
            "mod": {
                "type": "object",
                "properties": {
                    **{k: {"description": d} for k, d in MOD_FIELDS.items()},
                    "id": {"type": "string", "description": MOD_FIELDS["id"]},
                    "name": {"type": "string", "description": MOD_FIELDS["name"]},
                    "version": {"type": "string", "description": MOD_FIELDS["version"]},
                    "enabled": {"type": "boolean", "description": MOD_FIELDS["enabled"]},
                    "experimental": {"type": "boolean",
                                     "description": MOD_FIELDS["experimental"]},
                    "tags": {"type": "array", "items": {"type": "string"},
                             "description": MOD_FIELDS["tags"]},
                    "load_order": {"type": "integer",
                                   "description": MOD_FIELDS["load_order"]},
                    "priority": {"type": "integer", "description": MOD_FIELDS["priority"]},
                    "loader_flags": {"type": "array", "items": {"type": "string"},
                                     "description": MOD_FIELDS["loader_flags"]},
                    "restore_options": {"type": "array",
                                        "items": {"enum": sorted(_option_names())},
                                        "description": MOD_FIELDS["restore_options"]},
                    "multiplayer_scope": {
                        "enum": ["cosmetic", "deterministic-shared",
                                 "host-authoritative", "local-only"],
                        "description": MOD_FIELDS["multiplayer_scope"]},
                },
                "additionalProperties": False,
            },
            "content": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "kind": {"enum": sorted(CONTENT_FIELDS),
                                 "description": "Content kind."},
                        "id": {"type": "string",
                               "description": "Unique within this mod and kind."},
                    },
                    "required": ["kind"],
                    "allOf": content_branches,
                },
            },
            "requires": {
                "type": "object",
                "description": "Oldest RSMM CLI / loader version this mod runs on.",
                "properties": {
                    "cli": {"type": "integer", "minimum": 1,
                            "description": "Oldest CLI version (cli_version)."},
                    "loader": {"type": "integer", "minimum": 1,
                               "description": "Oldest loader version."},
                },
                "additionalProperties": False,
            },
            "patch": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"kind": {"enum": sorted(PATCH_FIELDS)}},
                    "required": ["kind"],
                    "allOf": patch_branches,
                },
            },
        },
        "required": ["mod"],
    }
