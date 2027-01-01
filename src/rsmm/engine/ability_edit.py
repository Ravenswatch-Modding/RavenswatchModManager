"""Ability edits declared in a manifest, applied to a hero's entity family.

A custom hero (``kind = "hero"``) lists its edits as ``[[content.abilities]]``
steps, applied in order to the BASE hero's entities, by the part names
``rsmm entity-graph <Base>`` shows. The hero kind then renames the family, so
the edits land in the hero's own entities and no other hero is touched.

One step per table::

    clone = "Ability Secondary"           a group, or a list of parts
    as = "Echo"                           new group name (required for a group)
    suffix = " Echo"                      appended to every copied part's name
                                          (default: " " + as)
    rename = { "Step 2" = "Step 3" }      exact new names for some copies (the
                                          rest take the suffix)
    from = "Juliet"                       copy from another hero's entity, or
                                          any entity by its path under
                                          EntitySettings ("Objects/Magical_Objects/
                                          Common/Dash_Crit_Chance")

    clone = { "Step 2" = "Step 3" }       copy parts under exact new names
                                          (may still specify "from")

    set = "Primary Ability Shots Delay.value"
    value = 0.2                           a number, bool or [x, y, z]; a number
                                          linked to another part becomes this
                                          literal (the link is dropped)

    set = "My Spawner.position[8]"        the n-th number inside an object
    value = 1.5708                        field (the spawn's yaw, radians)

    link = "Primary Ability Shoot Timer.on_end"
    to = "State Secondary Ability"        "" points it at nothing

    add_link = "State Secondary Ability.activates"
    to = "Secondary Ability Clip Echo"

    remove_link = "State Secondary Ability.activates[0]"

    remove_link = "On Damage Received.activates"    the same, by what it points at:
    to = "Modifier"                       steady when other steps change the order

    percent = "Descripton Format.obj_4"   a card slot shown x100 as a percentage
    value = true                          (false: the plain number)

    round = "Descripton Format.obj_4"     a card slot shown as a whole number,
                                          truncated: 1.9 shows 1 (format 2)

    retarget = "My Spawner Value"         point the part's link into ANOTHER
    node = "Heroes\\Hero_Kintaro\\Hero_Kintaro_Special_Delayed_AOE.entity.ot|Radius"
                                          entity at that node (a spawner value's
                                          target: the spawned entity's number);
                                          links held in the part's own
                                          sub-objects (an FX emitter) move too

    animatic_clip = "Dash Ability Anim"   play another clip in an animatic,
    value = "Characters\\Heroes\\X\\Animations\\X_Dash.fbx"
                                          its length taken from the clip

    sound_volume = "Dash FMod Event"      a sound's volume (1 = as shipped)
    value = 0.5

    curve = "Grow Anim"                   a number over time: a value-anim
    keys = [[0, 0], [0.2, 1.3], [1, 1]]   part's keys, [time, number], time
    seconds = 0.5                         0..1 of its length (``seconds``,
                                          optional); straight lines between.
                                          Copy one to shape (``clone``, e.g.
                                          Hero_Common's "Level Up Render
                                          Setting Intensity Value Anim"),
                                          ``link`` a number to it and start it
                                          from a state (``add_link``)

    swap_ref = "Wolf FX Spawner"          re-point every link in the part (and
    node = "Old Hit FX"                   its sub-objects) from ``node`` to
    to = "New Hit FX"                     ``to``, any kind; ``from`` reads
                                          ``node`` from another entity

    append_operand = "Damage Multiply"    one more operand of a value operation
    to = "Bonus Damage Value"             (an f32 node of this entity)

    add_selector = "Attack Selector"      a first branch on a component
    to = "Empowered Attack"               selector: pick ``to`` while ``condition``
    condition = "State Empowered"         (a state, value or get-value) holds

    unlink_reads = "Attack Cooldown"      every number slot of the part (and
                                          its sub-objects) that reads another
                                          part keeps its own number instead

    add_physics = "DEF.Hair01"            a simulated body on a bone (hair,
    parent = "DEF.Head"                   cloth, tail), sprung to ``parent``;
    preset = "hair"                       ``parent`` gets an anchor when it has
    values = { stiffness = 5.0 }          no body. ``preset`` hair / cloth /
                                          tail / ornament / stiff (default: by
                                          the bone's name); ``values`` over it:
                                          shape (box / sphere / cylinder /
                                          capsule), radius, length, depth (m),
                                          mass, damping, friction, swing, twist
                                          (degrees), stiffness, spring_damping,
                                          link (number from the chain root)
    set_physics = "DEF.PHY.Hat.L"         rewrite a bone's body and spring from
    preset = "stiff"                      a preset and ``values``, as above
    remove_physics = "DEF.PHY.HatF"       the bone follows the animation again
                                          (bones sprung to it move to its parent)

    set_effect = "Fx Ultimate 2 Loop"     the look an effect part plays
    value = "Settings\\...\\X.vfx.ot"     (every look it has is replaced)

    add_effect = "My Trail Fx"            a new effect part: a copy of
    donor = "Fx Primary Evasion"          ``donor`` (same file, same bone and
    value = "Settings\\...\\X.vfx.ot"     offset) playing ``value``, started
    to = "Basic Attack Anim"              by animatic ``to`` at ``start`` s
    start = 0.1                           (the animatic needs a cine bloc)

    Both refuse a look the caches that preload the entity do not list: it
    would load as null. Any look the hero's own effects use is listed.

    scale_by_talent = ["Bite Damage"]     value / multiply nodes scaled by a
    talent = "Attack Feral Bite"          talent's per-rarity factor (``tag``
    values = [10, 20, 30, 40]             "Attack" by default; ``percent``
                                          true: the values are percents);
                                          ``factor = <part>`` reuses one

    talent_number = "Bleed Stacks"        a per-rarity value node of the
    talent = "Attack Feral Bite"          talent, also shown on its card as
    values = [1, 2, 3, 4]                 the next ``{N}``; ``flag = true``
                                          adds the talent's owned flag

    talent_text = "Hero_Name"             a text on the talent's card as the
    talent = "Defense Dash"               next ``{N}``: key ``talent_text`` of
                                          ``bank`` (default: the bank of the
                                          card's own text). On a frame hero,
                                          "Hero_Name" is the hero's own name

    owner_read = "Owner Bite Damage"      in a spawned entity (``entity``), a
    entity = "Wisp"                       value read from its owner's part
    node = "Bite Damage"                  ``node`` (``from``: the owner, default
                                          the main entity), switched on at
                                          start-up with its other owner reads

    level_linear = "Bite Damage"          a node's number becomes
    value = 2.5                           ``base + value * hero level``
    base = 10

    add_status = ["Bite Hit Damage"]      damage records also apply ``status``
    status = "Bleed"                      while ``switch`` (a state or flag of
    switch = "Skill Attack Bite Owned"    this entity) is on; Marked needs
    talent = "Attack Feral Bite"          ``duration`` (seconds, or a value part)
                                          status = "blood-wolf:Frostbite" is a
                                          status the mod declared (kind
                                          ``status``): it needs ``duration``
                                          and takes ``amount`` (same forms)

    read = "Stagger Label.value_22"       a number slot reads another part's
    to = "Dt Entity Hittable Listener"    output, picked by ``accessor`` (an
    accessor = 0x1acadef8                 engine id; a life-bar listener's
                                          current HP here)

    label_format = "Boss Name"            a label shows a String Format built
    text = "{0}  {1}"                     here: a literal template whose {N}
    inputs = [ { node = "Name Get Value", are the inputs, each read from a part
                 accessor = 0x16abf2f0,   (``<entity>|<part>`` for another
                 type = "text" }, ... ]   file's) through ``accessor``; type
                                          "text" or "number"
    label_format = "Trait Ability Controller.value_18"   the same String
                                          Format, read by any text slot: a
                                          trait or ability description that
                                          shows live numbers (Hero_Piper's)

    add_subobject = "Wolf Basic Attack Combo.bytes_4"   append a copy of entry
    donor_index = 1                       ``donor_index`` of that id list (a
    replace_ref = { "Step 2" = "Step 3" } combo's steps), its links to the
                                          named parts re-pointed

Building blocks: one step that expands into the clone / set / link steps a
mod used to write by hand (expanded before the steps run, so a mistake in one
reports the building block's own step number)::

    targets = "Spread"                    "Spread Target Computer": picks up to
    count = 3                             ``count`` enemies (0: every one) within
    radius = 4.5                          ``radius`` m around the entity, through
    to = "Event Initialize"               its own "Spread Traverser" / "Spread
    hit = "Spread Damage"                 Radius" / "Spread Max Targets" (copied
                                          whole from Kintaro's quest lightning, so
                                          no other hero's part has to be patched
                                          in). ``to`` (optional): a state whose
                                          ``activates`` switches them on. ``hit``
                                          (optional): a damage part; adds "Spread
                                          Target Attack", which hits the picked
                                          enemies with it (activate it yourself,
                                          when the hit should land)

    listen = "ENEMY_DEAD_AROUND"          a listener that switches the state in `to`
    to = "Event On Enemy Dead Around"     on each time the named event reaches this
                                          entity (the state must exist; `event`
                                          makes an empty one)

    notify_owner = "MY_MOD_EVENT"         the owning hero receives named event
    to = "Event On Bomb Bleed Kill"       MY_MOD_EVENT every time the state runs
                                          (a talent's ``on = ...`` listener on the
                                          hero hears it)

    no_damage = "Attacking Damage"        the damage part deals nothing: no
                                          damage, crit, stagger or push; its
                                          debuff list (bytes_36) is kept, so a
                                          zero-damage hit can still plant one

``entity = "FX"`` (or a full stem) on any step targets another member of the
family, e.g. ``Hero_Piper_FX``; the default is the gameplay entity.

After the last step every edited entity goes through ``entity_check``: an
error (a link into an entity this hero does not carry, a sub-object with no
owner, ...) stops the apply rather than install an ability that does nothing.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field

from . import entity_check as CK
from .entity_graph_edit import _TEXT_EMPTY, EntityEditError, EntityFile, id_list_bounds

MAX_NUMBERED_EDITS = 10_000

_OPS = ("clone", "set", "link", "add_link", "remove_link", "percent", "round", "add_subobject",
        "replace_subobject", "switch_off", "override", "retarget", "retarget_targets", "event",
        "state", "listen", "append_operand", "add_cinebloc", "animatic_speed", "animatic_clip",
        "sound_volume", "inline_width",
        "add_selector", "set_spawn_entry", "add_spawn_entry", "unlink_reads", "add_physics",
        "set_physics", "remove_physics",
        "add_effect", "set_effect", "lend", "curve",
        "swap_ref", "scale_by_talent", "talent_number", "talent_text", "owner_read",
        "scale_with_level",
        "level_linear", "add_status", "read", "label_format",
        # building blocks (expanded by _expand before the loop)
        "targets", "notify_owner", "notify", "no_damage")
#: Every key a step may carry; anything else is a typo that would otherwise be
#: ignored silently (a `rename` the old clone did not read left its copies
#: under the default suffix, and the next step found nothing).
_KEYS = {*_OPS, "value", "to", "entity", "as", "as_new", "suffix", "from", "rename",
         "donor_index", "donor", "replace_ref", "node", "from_kind", "condition", "talent",
         "values", "tag", "flag", "factor", "base", "status", "switch", "duration", "amount",
         "status_damage",
         "accessor", "text", "inputs", "count", "radius", "hit", "parent", "preset",
         "start", "int", "bank", "omit", "index", "prepend", "keys", "seconds"}

#: `targets`: Kintaro's quest lightning carries the whole pick-targets set,
#: linked among itself (computer -> traverser -> radius, computer -> max
#: targets, attack -> computer). Juliet's ricochet computer, the donor mods
#: reached for first, ships wired to a traverser whose shape is no radius, so
#: every use had to patch in Kintaro's (or Red's bomb's) shape as well.
_TARGETS_FROM = "Kintaro"
_TARGETS_DONOR = "Skill Attack Quest Lightning "
_TARGETS_PARTS = ("Target Computer", "Traverser", "Radius", "Max Targets")
#: Geppetto's dummy's sender: an event sent to the entity's owner (the hero).
_NOTIFY_FROM = "Heroes/Hero_Geppetto/Hero_Geppetto_Dummy"
_NOTIFY_DONOR = "Owner DUMMY_DESTROYED Event Sender"
#: Aladdin's quest sender broadcasts (mode 0, no targets). A sender with no
#: target reached no one in modes 0-2; this one reached the hero's own
#: listener on every send (41 of 41, in game 2026-12-12). Broadcast only works
#: from a donor that already has it: the flag decides whether `targets` is
#: stored, so it cannot be flipped on a copy.
_BROADCAST_FROM = "Hero_Aladdin"
_BROADCAST_DONOR = "AERIAL_CATCH_QUEST_COMPLETE Event Sender"
#: A damage part made harmless: base damage, its multiplier, crit (off, 0, 0),
#: stagger, push (-1: none) and the three hit-reaction switches. Measured on
#: Blood Wolf's orb contact detector and spread seed (Pam, in game 2026-11).
_NO_DAMAGE = (("value_2", 0.0), ("value_4", 0.0), ("value_26", False), ("value_27", 0.0),
              ("value_28", 0.0), ("value_31", 0.0), ("value_35", -1), ("value_38", False),
              ("value_39", False), ("value_40", False))


def _expand(step: dict, n: int, member) -> list[dict]:
    """A building-block step as the plain steps it stands for (any other step
    as itself). ``entity`` carries over to every step it expands into."""
    if not isinstance(step, dict):
        return [step]
    on = {"entity": step["entity"]} if "entity" in step else {}
    if "targets" in step:
        extra = set(step) - {"targets", "count", "radius", "to", "hit", "entity"}
        name = step["targets"]
        count, radius = step.get("count", 1), step.get("radius")
        if extra or not isinstance(name, str) or not name.strip():
            raise AbilityEditError(f"ability step {n}: targets = '<name>', count = <n>, "
                                   "radius = <m> (to, hit optional)")
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise AbilityEditError(f"ability step {n}: targets count is a whole number "
                                   "(0: every enemy in range)")
        if isinstance(radius, bool) or not isinstance(radius, int | float) or radius <= 0:
            raise AbilityEditError(f"ability step {n}: targets radius is a distance in m above 0")
        parts = [*_TARGETS_PARTS, *(["Target Attack"] if step.get("hit") else [])]
        out = [
            {"clone": [_TARGETS_DONOR + p for p in parts], "from": _TARGETS_FROM,
             "rename": {_TARGETS_DONOR + p: f"{name} {p}" for p in parts}},
            {"set": f"{name} Radius.value", "value": float(radius)},
            {"set": f"{name} Max Targets.value", "value": count},
            # Kintaro's delay between strikes lives in another entity
            {"link": f"{name} Target Computer.ref_12", "to": ""}]
        if step.get("hit"):
            out.append({"link": f"{name} Target Attack.ref_4", "to": str(step["hit"])})
        if step.get("to"):
            out += [{"add_link": f"{step['to']}.activates", "to": f"{name} {p}"}
                    for p in ("Radius", "Max Targets", "Traverser", "Target Computer")]
        return [{**on, **s} for s in out]
    for key, frm, donor, label in (
            ("notify_owner", _NOTIFY_FROM, _NOTIFY_DONOR, "Owner {} Sender"),
            ("notify", _BROADCAST_FROM, _BROADCAST_DONOR, "Broadcast {} Sender")):
        if key not in step:
            continue
        event = step[key]
        if set(step) - {key, "to", "entity"} or not isinstance(event, str) \
                or not event.strip() or not step.get("to"):
            raise AbilityEditError(f"ability step {n}: {key} = '<EVENT>', "
                                   "to = <state that sends it>")
        part = label.format(event)
        link = {**on, "add_link": f"{step['to']}.activates", "to": part}
        # A previous apply may already have written this sender.
        hits = [c for c in member(step).graph().components if c.name == part]
        if len(hits) == 1 and hits[0].cls == "oCEntityCpntNamedEventSenderSettings":
            from . import entity_fields as EF
            fields = {f.name: f.text for f in EF.fields(hits[0])}
            if fields.get("event") == event and fields.get("broadcast") == str(key == "notify"):
                return [link]
        return [{**on, "clone": [donor], "from": frm, "rename": {donor: part}},
                {**on, "set": f"{part}.event", "value": event}, link]
    if "no_damage" in step:
        if set(step) - {"no_damage", "entity"} or not isinstance(step["no_damage"], str):
            raise AbilityEditError(f"ability step {n}: no_damage = '<damage part>'")
        return [{**on, "set": f"{step['no_damage']}.{f}", "value": v} for f, v in _NO_DAMAGE]
    return [step]


class AbilityEditError(ValueError):
    pass


def _read(ef: EntityFile, step: dict) -> None:
    """``read = "Part.value_N"`` or ``"Part.obj_field[k]"``, ``to``, ``accessor``:
    the slot reads ``to``."""
    from . import entity_fields as EF
    part, _, fld = str(step["read"]).rpartition(".")
    acc = step.get("accessor")
    if not part or not step.get("to") or not isinstance(acc, int) or isinstance(acc, bool):
        raise AbilityEditError("read = 'Part.value_N', to = <part>, accessor = <int>")
    c = ef.component(part)
    if "[" in fld and fld.endswith("]"):
        base, _, raw_idx = fld[:-1].partition("[")
        try:
            k = int(raw_idx)
        except ValueError as e:
            raise AbilityEditError(f"read: invalid slot index in {fld!r}") from e
        base = EF.canonical(c.cls, base)
        f = next((x for x in EF.fields(c) if x.name == base and x.kind in ("obj", "obj[]")), None)
        if f is None:
            raise AbilityEditError(f"read: {part!r} has no object field {base!r}")
        vps = ef._value_pickers(c)
        in_field = [t for t in vps if f.offset <= t.offset < f.offset + f.size]
        if not 0 <= k < len(in_field):
            raise AbilityEditError(
                f"read: {part!r}.{base} has {len(in_field)} value slot(s), no index {k}")
        ef.source_value(part, vps.index(in_field[k]), str(step["to"]), accessor=acc)
        if base == "position" and k == 0:
            c2 = ef.component(part)
            f2 = next(x for x in EF.fields(c2) if x.name == base and x.kind in ("obj", "obj[]"))
            in_field2 = [t for t in ef._value_pickers(c2)
                         if f2.offset <= t.offset < f2.offset + f2.size]
            p = ef.objects[c2.index - 1]
            vp_at = len(p) - len(c2.body) + in_field2[0].offset
            if (vp_at >= 8 and p[vp_at - 8:vp_at - 4] == b"\x22\x22\xbb\xaa"
                    and p[vp_at - 4:vp_at] == b"\x00\x00\x00\x00"):
                struct.pack_into("<I", p, vp_at - 4, 1)
        return
    fld = EF.canonical(c.cls, fld)
    values = [x.name for x in EF.fields(c) if x.kind == "value"]
    if fld not in values:
        raise AbilityEditError(f"read: {part!r} has no value field {fld!r} ({', '.join(values)})")
    ef.source_value(part, values.index(fld), str(step["to"]), accessor=acc)


#: The accessor a label's text slot reads a String Format through (every
#: shipped label that shows one: Play_Book_Page, Recap_Book_Page, Tuto_Page_7).
_LABEL_READS_FORMAT = 0x13800d8d
#: String Format input types (the oCDynamicTypePicker tag): 0 decimal, 1 int,
#: 5 text (Character_Common "Alive Flags String Format"). Only the tag's LOW
#: BYTE means anything: 538 of 1515 shipped inputs carry garbage high bytes
#: (00 cd cd cd), so a reader must mask with 0xff before comparing.
_FORMAT_INPUT_TYPES = {"number": 0, "int": 1, "text": 5}


def _label_format(ef: EntityFile, step: dict, read, seed: str) -> None:
    """``label_format = <LabelUi part>``, ``text``, ``inputs``: a new String
    Format part (literal ``text`` template, one input per ``inputs`` entry)
    and the label's text slot pointed at it."""
    import struct

    from . import cooked
    from . import entity_fields as EF
    from . import entity_graph as EG
    from . import entity_parts as P
    from .entity_graph_edit import kind_label
    from .hero_kit import point
    label = str(step["label_format"])
    text, inputs = step.get("text"), step.get("inputs")
    if not isinstance(text, str) or not isinstance(inputs, list) or not inputs:
        raise AbilityEditError("label_format needs text = '<template>' and inputs = [ ... ]")
    # "Part.value_N": any text slot reads the format (a trait description)
    part, _, fld = label.rpartition(".")
    slot = None
    fld = EF.canonical(next((c.cls for c in ef.graph().components if c.name == part), ""), fld)
    if part and fld.startswith("value_"):
        values = [x.name for x in EF.fields(ef.component(part)) if x.kind == "value"]
        if fld not in values:
            raise AbilityEditError(f"label_format: {part!r} has no value field {fld!r}")
        slot = values.index(fld)
    elif ef.component(label).cls != "oCEntityCpntLabelUiSettings":
        raise AbilityEditError(f"label_format: {label!r} is not a label or a 'Part.value_N' "
                               "text slot")

    def link_to(node: str) -> P.Link:
        ref, bar, name = node.partition("|")
        if not bar:
            c = ef.component(node)
            return P.Link(c.guid, f"[{kind_label(c.cls)}] {ef.name}\\"
                          + (f"{c.group}\\" if c.group else "") + c.name)
        ref_path = source_entity_ref(ref)
        raw = read(ref_path) if ref_path else None
        if raw is None:
            raise AbilityEditError(f"label_format: no entity {ref!r}")
        stem = ref_path.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
        hits = [c for c in EG.parse(raw, stem).components if c.name == name]
        if len(hits) != 1:
            raise AbilityEditError(f"label_format: {stem} has {len(hits)} parts named {name!r}")
        c = hits[0]
        return P.Link(c.guid, f"[{kind_label(c.cls)}] {stem}\\"
                      + (f"{c.group}\\" if c.group else "") + c.name)

    w = P.PartWriter(ef, seed)
    entry_cls = cooked.FORMAT_ENTRY_CLASSES[0]
    entries = b""
    for i, inp in enumerate(inputs):
        acc = inp.get("accessor") if isinstance(inp, dict) else None
        if not isinstance(inp, dict) or not inp.get("node") \
                or inp.get("type") not in _FORMAT_INPUT_TYPES \
                or not isinstance(acc, int) or isinstance(acc, bool):
            raise AbilityEditError(f"label_format: input {i} needs node, accessor (int) and "
                                   f"type ({', '.join(_FORMAT_INPUT_TYPES)})")
        kind = _FORMAT_INPUT_TYPES[inp["type"]]
        empty = _TEXT_EMPTY if kind == 5 else bytes(4)
        num = P.Num(kind, empty, source=link_to(str(inp["node"])), key=inp["accessor"])
        entries += P._B + struct.pack("<II", w.ci(entry_cls), kind) + P.num_bytes(num, w.ci) \
            + struct.pack("<I", 0) + P._E
    template = P.Num(5, P._lstr(text) + _TEXT_EMPTY[4:])
    name = f"{part} {fld} Format" if slot is not None else f"{label} Format"
    fmt = w.add("oCEntityCpntStringFormatValueSettings", name, flags=0x101,
                body=P.num_bytes(template, w.ci) + struct.pack("<I", len(inputs)) + entries)
    if slot is not None:
        try:
            ef.source_value(part, slot, name, accessor=_LABEL_READS_FORMAT)
        except EntityEditError as e:
            raise AbilityEditError(f"label_format: {e}") from e
        return
    point(ef, label, "value_21", fmt.guid, fmt.path)
    # the accessor after the picker: how a label reads a String Format
    c, f, at = ef._field(label, "value_21")
    sub = EG.Component(0, c.cls, "", "", b"", None, body=c.body[f.offset:f.offset + f.size],
                       classes=c.classes)
    toks = EG.tokens(sub)
    r = next(k for k, t in enumerate(toks) if t.kind == "ref")
    acc = toks[r + 1]
    if acc.kind != "bytes" or acc.size != 4:
        raise AbilityEditError(f"label_format: {label!r} value_21 has no accessor after its link")
    p = ef.objects[c.index - 1]
    struct.pack_into("<I", p, at + f.offset + acc.offset, _LABEL_READS_FORMAT)


@dataclass
class Result:
    files: dict[str, bytes]                     # stem -> edited bytes
    resources: set[str] = field(default_factory=set)   # new resources to preload
    warnings: list[str] = field(default_factory=list)


def source_entity_ref(name: str) -> str:
    """A clone's ``from``: a hero name, or an entity path under EntitySettings."""
    if "/" not in name and "\\" not in name:
        return hero_entity_ref(name)
    p = name.replace("/", "\\").strip("\\")
    p = p.removeprefix("EntitySettings\\")
    return p if p.endswith(".entity.ot") else p.removesuffix(".entity") + ".entity.ot"


def hero_entity_ref(name: str) -> str:
    """``Juliet`` / ``Hero_Juliet`` -> ``Heroes\\Hero_Juliet\\Hero_Juliet.entity.ot``."""
    stem = name if name.startswith("Hero_") else f"Hero_{name}"
    return f"Heroes\\{stem}\\{stem}.entity.ot"


def _substitute_index(value, index: int, where: str):
    if isinstance(value, str):
        return value.replace("{n}", str(index))
    if isinstance(value, list):
        return [_substitute_index(item, index, where) for item in value]
    if isinstance(value, dict):
        expanded = {}
        for key, item in value.items():
            key = _substitute_index(key, index, where)
            if key in expanded:
                raise AbilityEditError(f"{where}: each index {index} repeats key {key!r}")
            expanded[key] = _substitute_index(item, index, where)
        return expanded
    return value


def _expand_entities(steps: list[dict]) -> list[dict]:
    """One step per name in `entities`, as if written once per entity: the
    same fix on several of a hero's own entities is written once (#629)."""
    out = []
    for position, step in enumerate(steps, 1):
        if not isinstance(step, dict) or "entities" not in step:
            out.append(step)
            continue
        names = step["entities"]
        if "entity" in step:
            raise AbilityEditError(f"ability step {position}: use entity or entities, not both")
        if (not isinstance(names, list) or not names
                or not all(isinstance(n, str) and n for n in names)):
            raise AbilityEditError(f"ability step {position}: entities needs a list of "
                                   "entity names")
        rest = {k: v for k, v in step.items() if k != "entities"}
        out.extend({**rest, "entity": n} for n in names)
    return out


def expand_numbered_steps(steps: list[dict]) -> list[dict]:
    """Expand `entities` and `each` before numbering edits, just as if they
    were written out."""
    expanded = []
    for position, step in enumerate(_expand_entities(steps), 1):
        if not isinstance(step, dict) or "each" not in step:
            expanded.append(step)
            continue
        where = f"ability step {position}"
        bounds = step["each"]
        if (not isinstance(bounds, list) or len(bounds) != 2
                or any(type(bound) is not int for bound in bounds) or bounds[0] > bounds[1]):
            raise AbilityEditError(f"{where}: each needs [first, last] "
                                   "with integer bounds in order")
        first, last = bounds
        count = last - first + 1
        if count > MAX_NUMBERED_EDITS:
            raise AbilityEditError(f"{where}: each can expand to at most "
                                   f"{MAX_NUMBERED_EDITS:,} edits")
        template = {key: value for key, value in step.items() if key != "each"}
        if "set" in template and "values" in template:
            values = template.pop("values")
            if "value" in template or not isinstance(values, list) or len(values) != count:
                raise AbilityEditError(f"{where}: use either value or values with {count} entries")
            expanded.extend(_substitute_index({**template, "value": value}, index, where)
                            for index, value in enumerate(values, first))
        else:
            expanded.extend(_substitute_index(template, index, where)
                            for index in range(first, last + 1))
    return expanded


def _physics(ef: EntityFile, op: str, step: dict) -> None:
    """Bone physics steps; see engine/bone_physics.py (format not proven in game)."""
    from . import bone_physics as BP
    bone = str(step[op])
    try:
        if op == "remove_physics":
            BP.remove_bone(ef, bone)
            return
        values = step.get("values") or {}
        if not isinstance(values, dict):
            raise AbilityEditError(f"{op}: values is a table, e.g. {{ stiffness = 5.0 }}")
        p = BP.params(step.get("preset"), bone, values)
        if op == "set_physics":
            BP.set_bone(ef, bone, p)
        elif not step.get("parent"):
            raise AbilityEditError("add_physics needs parent = <the bone it hangs from>")
        else:
            BP.add_bone(ef, bone, str(step["parent"]), p)
    except BP.PhysicsError as e:
        raise AbilityEditError(f"{op} {bone!r}: {e}") from e


_FX_CLS = "oCEntityCpntFxSettings"


def _looks(ef: EntityFile, part: str) -> set[str]:
    """The .vfx.ot paths an Fx part's own setups play (bytes_1: u32 n + ids)."""
    from . import entity_fields as EF
    c = ef.component(part)
    if c.cls != _FX_CLS:
        raise AbilityEditError(f"{part!r} is a {c.cls}, not an effect (Fx) part")
    f = next(x for x in EF.fields(c) if x.name == "bytes_1")
    b = c.body[f.offset:f.offset + f.size]
    out = set()
    for i in struct.unpack_from(f"<{struct.unpack_from('<I', b)[0]}I", b, 4):
        p = bytes(ef.objects[i])
        for m in re.finditer(rb"\.vfx\.ot", p):
            for st in range(m.start() - 1, max(3, m.start() - 300), -1):
                if struct.unpack_from("<I", p, st - 4)[0] == m.end() - st:
                    out.add(p[st:m.end()].decode("latin-1"))
                    break
    return out


def _preloaded(stem: str, vfx: str) -> None:
    """Refuse a look a cache that preloads ``stem`` does not list."""
    own = f"\\{stem}.entity.ot".lower()
    caches = {k: v for k, v in CK._cache_index().items() if any(p.lower().endswith(own) for p in v)}
    if not caches:
        raise AbilityEditError(f"no shipped cache preloads {stem}; its effects cannot change")
    missing = sorted(k for k, v in caches.items() if vfx not in v)
    if missing:
        raise AbilityEditError(f"{vfx} is not preloaded with {stem} ({', '.join(missing)}); "
                               "pick a look the hero's own effects use")


def _effect(ef: EntityFile, op: str, step: dict, seed: str, own_cache: bool) -> None:
    from . import hero_ability as HA
    vfx = str(step.get("value") or "")
    if not vfx.lower().endswith(".vfx.ot"):
        raise AbilityEditError(f"{op} needs value = <Settings\\...\\name.vfx.ot>")
    if not own_cache:
        _preloaded(ef.name, vfx)
    part = str(step[op])
    if op == "add_effect":
        if not step.get("donor") or not step.get("to"):
            raise AbilityEditError("add_effect needs donor = <an Fx part to copy> and "
                                   "to = <the animatic that starts it>")
        donor = ef.component(str(step["donor"]))
        _looks(ef, donor.path)
        part = next(iter(ef.clone([donor.path], rename={donor.name: part}, seed=seed).values()))
        ef.add_cinebloc(str(step["to"]), part, float(step.get("start", 0.0)))
    for old in _looks(ef, part):
        HA.set_fx(ef, part, vfx, old=old)


def _lend(ef: EntityFile, step: dict, seed: str, read, child: bool = False) -> None:
    """A shipped hero's part and everything it reaches, copied into a hero
    written from scratch as a button's template is (ability_template.lend),
    started by nothing: a later step links it."""
    from . import ability_template as AT
    from . import hero_frame as HF
    if not step.get("from"):
        raise AbilityEditError("lend needs from = <the shipped hero> (Piper)")
    if not any(c.name == HF.KIT_EVENT for c in ef.graph().components):
        if not child:
            raise AbilityEditError("lend is for a hero made with frame and no base, "
                                   "or one of its frame.entities")
        # a frame.entities child (a summon): its own empty event, as a hero's
        from . import talent_writer as TW
        TW.TalentWriter(ef, f"{seed}:kit-event", "Kit").state(HF.KIT_EVENT, flags=TW.EVENT)
    try:
        tpl = AT.Template(str(step["from"]).removeprefix("Hero_"), str(step["lend"]),
                          omit=AT.parse_omit(step.get("omit")))
        AT.lend(ef, HF.common(read, "Hero_Common"), read, tpl, slot_ctl="",
                seed=seed, sink=HF.KIT_EVENT, part=True)
    except AT.TemplateError as e:
        raise AbilityEditError(str(e)) from e


#: ``Part.value_N -> name``: positional fields the steps named that have a
#: readable name (``entity_fields.ALIASES``). The apply writes them beside the
#: mod for ``rsmm lint`` to suggest; a step needs its part's class to know, so
#: only a build can tell.
HINTS: set[str] = set()


def _hint(ef: EntityFile, spec) -> None:
    from . import entity_fields as EF
    if not isinstance(spec, str):
        return
    part, _, fld = spec.rpartition(".")
    base = fld.partition("[")[0]
    cls = next((c.cls for c in ef.graph().components if c.name == part), "") if part else ""
    alias = EF.readable(cls, base)
    if alias != base:
        HINTS.add(f"{part}.{base} -> {alias}")


def apply(files: dict[str, bytes], steps: list[dict], *, main: str, seed: str,
          read=None, aliases: dict[bytes, str] | None = None,
          refs: dict[str, str] | None = None,
          clip_lengths: dict[str, float] | None = None,
          own_cache: bool = False, lend_seed: str | None = None,
          check: bool = True, child: bool = False) -> Result:
    """Apply ``steps`` to ``files`` (entity stem -> bytes, the base family).
    ``aliases`` (alias GUID -> entity ref) lets an override reach an ancestor
    the entity inherits by alias (a hero written from scratch reaches
    Hero_Common and Character_Common only that way). ``refs`` (stem -> entity
    ref) names the files edited together, so the check reads each one's
    EDITED bytes when another of them links to it. ``own_cache``: the files
    get a preload cache written for them (a hero written from scratch), which
    lists any look an effect step brings in, so no shipped cache must.
    ``lend_seed``: the seed a ``lend`` step copies under (a button's template
    lends under the hero's own), so parts a template button or an earlier
    lend of the same donor copied are reused. ``check=False`` skips the
    whole-file check (:func:`entity_check.check`) for a caller that edits
    the files again and checks the finished bytes itself. ``child``: the files
    are a frame hero's own entity (``frame.entities``), where ``lend`` may
    add the empty event it needs."""
    read = read or CK._corpus_reader
    edits: dict[str, EntityFile] = {}
    #: (step, stem, part, {GUID: label}): links an override copied from a
    #: donor that name the donor's own parts; a later step may still re-point
    #: or clear them, so they are judged after the last step.
    loose: list[tuple[int, str, str, dict[bytes, str]]] = []

    def member(step: dict) -> EntityFile:
        want = str(step.get("entity") or main)
        stem = want if want in files else f"{main}_{want}"
        if stem not in files:
            raise AbilityEditError(f"no family entity {want!r}; have {', '.join(sorted(files))}")
        if stem not in edits:
            edits[stem] = EntityFile(files[stem], stem)
        return edits[stem]

    # A building block keeps its own step number (its errors and its one
    # clone's seed), so the steps after it number as they did before.
    # Expand each block after earlier steps have written their senders.
    flat = ((n, s) for n, st in enumerate(expand_numbered_steps(steps), 1)
            for s in _expand(st, n, member))
    for n, step in flat:
        if not isinstance(step, dict):
            raise AbilityEditError(f"ability step {n} is not a table")
        # `percent` and `round` are also talent_number's bool options (`percent`
        # is scale_by_talent's too); only a slot name (a string) makes either a step.
        ops = [op for op in _OPS
               if op in step and not (op in ("percent", "round") and isinstance(step[op], bool))]
        if len(ops) != 1:
            raise AbilityEditError(f"ability step {n} needs exactly one of {', '.join(_OPS)}")
        unknown = set(step) - _KEYS
        if unknown:
            raise AbilityEditError(f"ability step {n} has no key {', '.join(sorted(unknown))}")
        op = ops[0]
        try:
            ef = member(step)
            _hint(ef, step[op])
            if op == "clone":
                _clone(ef, step, f"{seed}:{n}", read)
            elif op == "add_subobject":
                _add_subobject(ef, step, read)
            elif op == "replace_subobject":
                _replace_subobject(ef, step, read)
            elif op == "switch_off":
                # A damage debuff entry that never applies, kept in its list.
                part, fld, i = _list_entry(ef, str(step["switch_off"]), "switch_off")
                if i is None:
                    raise AbilityEditError("switch_off names one entry: 'Part.field[i]'")
                ef.switch_off_subobject(part, fld, i)
            elif op == "event":
                # A new empty one-frame event state (a trigger), for a file
                # that has none of its own to clone.
                from . import talent_writer as TW
                TW.TalentWriter(ef, f"{seed}:{n}", "Kit").state(str(step["event"]),
                                                                 flags=TW.EVENT)
            elif op == "state":
                from . import talent_writer as TW
                TW.TalentWriter(ef, f"{seed}:{n}", "Kit").state(str(step["state"]),
                                                                 flags=TW.PERSISTENT)
            elif op == "listen":
                # A listener for named event `listen` that switches state `to`
                # on, in a file that has that state.
                from . import talent_writer as TW
                if not step.get("to"):
                    raise AbilityEditError("listen needs to = <state>")
                try:
                    fires = TW.link_to(ef, str(step["to"]))
                except EntityEditError as e:
                    raise AbilityEditError(f"listen: no state {step['to']!r} here") from e
                TW.TalentWriter(ef, f"{seed}:{n}", "Kit").named_listener(
                    f"{step['listen']} Event Listener", str(step["listen"]), fires)
            elif op == "override":
                if links := _override(ef, step, f"{seed}:{n}", read, aliases):
                    loose.append((n, ef.name, str(step["override"]), links))
            elif op == "retarget":
                _retarget(ef, step, read)
            elif op == "add_cinebloc":
                if not step.get("to") or "value" not in step:
                    raise AbilityEditError("add_cinebloc needs to = <part> and value = <start>")
                ef.add_cinebloc(str(step["add_cinebloc"]), str(step["to"]), float(step["value"]))
            elif op == "animatic_speed":
                if "value" not in step:
                    raise AbilityEditError("animatic_speed needs value = <rate>")
                ef.set_animatic_speed(str(step["animatic_speed"]), float(step["value"]))
            elif op == "animatic_clip":
                if not step.get("value"):
                    raise AbilityEditError("animatic_clip needs value = <.fbx clip path>")
                _animatic_clip(ef, str(step["animatic_clip"]), str(step["value"]),
                               clip_lengths=clip_lengths)
            elif op == "sound_volume":
                if "value" not in step:
                    raise AbilityEditError("sound_volume needs value = <volume>")
                c = ef.component(str(step["sound_volume"]))
                if c.cls != "oCEntityCpntFModEventSettings":
                    raise AbilityEditError(f"{c.name!r} is a {c.cls}, not a sound (FMod event)")
                ef.set_value(c.name, "volume", float(step["value"]))
            elif op == "curve":
                _curve(ef, str(step["curve"]), step.get("keys"), step.get("seconds"))
            elif op == "inline_width":
                if "value" not in step:
                    raise AbilityEditError("inline_width needs value = <metres>")
                ef.set_inline_width(str(step["inline_width"]), float(step["value"]))
            elif op == "add_selector":
                if not step.get("to") or not step.get("condition"):
                    raise AbilityEditError(
                        "add_selector needs to = <part> and condition = <state or value>")
                ef.prepend_selector_entry(
                    str(step["add_selector"]), str(step["to"]), str(step["condition"]))
            elif op == "set_spawn_entry":
                if "value" not in step:
                    raise AbilityEditError("set_spawn_entry needs value = <entity path>")
                ef.set_spawn_entry(
                    str(step[op]), int(step.get("index", 0)), str(step["value"]),
                    condition=str(step["condition"]) if step.get("condition") else None)
            elif op == "add_spawn_entry":
                if "value" not in step:
                    raise AbilityEditError("add_spawn_entry needs value = <entity path>")
                ef.add_spawn_entry(
                    str(step[op]), str(step["value"]),
                    condition=str(step["condition"]) if step.get("condition") else None,
                    prepend=bool(step.get("prepend", False)))
            elif op == "unlink_reads":
                from . import hero_ability as HA
                HA._unlink_value_reads(ef, str(step["unlink_reads"]))
            elif op == "swap_ref":
                if not step.get("node") or not step.get("to"):
                    raise AbilityEditError("swap_ref needs node = <old part> and to = <new part>")
                for old in _swap_node(ef, step, read):
                    ef.swap_refs(str(step["swap_ref"]), old, str(step["to"]),
                                 subobjects=True, cross_kind=True)
            elif op == "append_operand":
                if not step.get("to"):
                    raise AbilityEditError("append_operand needs to = <part>")
                ef.append_operand(str(step[op]), str(step["to"]))
            elif op == "scale_by_talent":
                edits[ef.name] = _scale_by_talent(ef, step, f"{seed}:{n}")
            elif op == "talent_number":
                edits[ef.name] = _talent_number(ef, step, f"{seed}:{n}")
            elif op == "talent_text":
                _talent_text(ef, step)
            elif op == "owner_read":
                _owner_read(ef, step, f"{seed}:{n}", files, edits, main, refs)
            elif op == "scale_with_level":
                if "value" not in step:
                    raise AbilityEditError("scale_with_level needs value = <ratio>")
                _scale_with_level(ef, str(step["scale_with_level"]), float(step["value"]),
                                  f"{seed}:{n}")
            elif op == "level_linear":
                if "value" not in step:
                    raise AbilityEditError(
                        "level_linear needs value = <per level> (and optional base = <offset>)")
                _level_linear(ef, str(step["level_linear"]), float(step["value"]),
                              float(step.get("base", 0.0)), f"{seed}:{n}")
            elif op in ("add_physics", "set_physics", "remove_physics"):
                _physics(ef, op, step)
            elif op == "lend":
                _lend(ef, step, lend_seed or f"{seed}:{n}", read, child)
            elif op in ("add_effect", "set_effect"):
                _effect(ef, op, step, f"{seed}:{n}", own_cache)
            elif op == "add_status":
                _add_status(ef, step, f"{seed}:{n}")
            elif op == "read":
                _read(ef, step)
            elif op == "label_format":
                _label_format(ef, step, read, f"{seed}:{n}")
            elif op == "retarget_targets":
                part, _, fld = str(step[op]).rpartition(".")
                if not part or not step.get("to"):
                    raise AbilityEditError("retarget_targets = 'Sender.targets', to = <spawner>")
                to = step["to"]
                if not isinstance(to, str) and not (
                        isinstance(to, list) and to and all(isinstance(t, str) for t in to)):
                    raise AbilityEditError("retarget_targets to = <spawner> or [<spawner>, ...]")
                ef.repoint_targets(part, fld, to)
            else:
                spec = str(step[op])
                if ".cinebloc[" in spec:
                    part, _, fld = spec.partition(".cinebloc[")
                    fld = "cinebloc[" + fld
                else:
                    part, _, fld = spec.rpartition(".")
                if not part:
                    raise AbilityEditError(f"{op} = {step[op]!r}: write it as 'Part.field'")
                if op == "set":
                    if "value" not in step:
                        raise AbilityEditError("set needs a value")
                    ef.set_value(part, fld, step["value"])
                elif op == "link":
                    ef.set_ref(part, fld, str(step.get("to") or "") or None)
                elif op == "add_link" and step.get("from"):
                    # A part of an entity this one inherits (Hero_Alt_Form_
                    # Common's "State Anim Split Alt Form Enable"): by identity.
                    from .entity_graph_edit import kind_label
                    src = _source(ef, step, read)
                    want = str(step["to"])
                    hits = [c for c in src.graph().components if c.name == want]
                    if len(hits) != 1:
                        raise AbilityEditError(f"add_link: {src.name} has {len(hits)} parts "
                                               f"named {want!r}")
                    t = hits[0]
                    label = (f"[{kind_label(t.cls)}] {src.name}\\"
                             + (f"{t.group}\\" if t.group else "") + t.name)
                    ef.add_external_ref(part, fld, t.guid, label)
                elif op == "add_link":
                    ef.add_ref(part, fld, str(step["to"]))
                elif op == "percent":
                    if not isinstance(step.get("value", True), bool):
                        raise AbilityEditError("percent takes value = true or false")
                    ef.set_format_mode(part, fld, step.get("value", True))
                elif op == "round":
                    if step.get("value", True) is not True:
                        raise AbilityEditError("round takes value = true")
                    ef.set_format_mode(part, fld, 2)
                else:
                    base, _, idx = fld.partition("[")
                    if idx:
                        ef.remove_ref(part, base, int(idx.rstrip("]")))
                    elif step.get("to"):
                        ef.remove_ref(part, base, _link_index(ef, part, base, str(step["to"])))
                    else:
                        raise AbilityEditError("remove_link names an element: 'Part.list[i]', "
                                               "or 'Part.list' with to = the part it points at")
        except (EntityEditError, KeyError, ValueError) as e:
            raise AbilityEditError(f"ability step {n} ({op}): {e}") from e

    for n, stem, part, links in loose:
        # by name, not component(): a later step may have removed the part
        # (nothing left to check) or added a second one of that name
        left = list(dict.fromkeys(links[r.guid] for c in edits[stem].graph().components
                                  if c.name == part for r in c.refs if r.guid in links))
        if left:
            raise AbilityEditError(
                f"ability step {n} (override): {stem}'s {part!r} still links to "
                f"{', '.join(left)}, which {stem} neither has nor inherits; re-point or "
                f"clear it (link = \"{part}.<field>\", to = ...)")

    out = Result(dict(files))
    edited_map: dict[str, bytes] = {}
    for stem, ef in edits.items():
        try:
            edited_map[stem] = ef.to_bytes()
        except EntityEditError as e:
            raise AbilityEditError(f"the ability edits to {stem} do not hold together: {e}") from e
    by_ref = {refs[s]: b for s, b in edited_map.items() if refs and s in refs}

    def check_read(ref: str):
        stem = ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
        return by_ref.get(ref) or edited_map.get(stem) or read(ref)

    for stem, edited in edited_map.items():
        if check:
            issues = CK.check(edited, files[stem], name=stem, read=check_read)
            errs = list(CK.errors(issues))
            if errs:
                raise AbilityEditError(
                    f"the ability edits to {stem} do not hold together:\n  "
                    + "\n  ".join(map(str, errs)))
            out.warnings += [f"{stem}: {i}" for i in issues
                             if not i.error and "no preload cache" not in i.message]
        out.resources |= CK.resource_paths(edited) - CK.resource_paths(files[stem])
        out.files[stem] = edited
    return out


def _link_index(ef: EntityFile, part: str, field: str, to: str) -> int:
    """The position in ``part``'s reference list ``field`` of the link to ``to``."""
    from . import entity_fields as EF
    f = EF.named(ef.component(part), field)
    if f is None or f.kind != "ref[]":
        raise AbilityEditError(f"{part!r} has no reference list {field!r}")
    hits = [i for i, x in enumerate(f.items)
            if x.text.rstrip().rsplit("\\", 1)[-1].removesuffix('""') == to]
    if len(hits) != 1:
        have = ", ".join(x.text.rstrip().rsplit("\\", 1)[-1] for x in f.items) or "nothing"
        raise AbilityEditError(f"{part}.{field} links to {to!r} {len(hits)} times "
                               f"(it links to: {have})")
    return hits[0]


def _clone(ef: EntityFile, step: dict, seed: str, read) -> None:
    what = step["clone"]
    rename = step.get("rename") or {}
    if isinstance(what, dict):
        if "rename" in step:
            raise AbilityEditError("clone map already supplies new names; omit 'rename'")
        if not what or not all(name and isinstance(target, str) and target
                               for name, target in what.items()):
            raise AbilityEditError("clone map needs source part names mapped to new part names")
        rename = what
        what = list(what)

    src = ef
    if step.get("from"):
        ref = source_entity_ref(str(step["from"]))
        raw = read(ref)
        if raw is None:
            raise AbilityEditError(f"no entity {ref}")
        src = EntityFile(raw, ref.rsplit("\\", 1)[-1][:-len(".entity.ot")])
    new_group = str(step.get("as") or "")
    groups = src.graph().groups()
    if isinstance(what, str) and what in groups:
        if not new_group:
            raise AbilityEditError(f"cloning group {what!r} needs 'as' (its new name)")
        names = [c.name for c in groups[what]]
        regroup = {what: new_group}
    else:
        names = [what] if isinstance(what, str) else [str(x) for x in what]
        regroup = {}
    # A copy keeps its source's override mark: copying an override (Scarlet's
    # "Event Initialize Starting Modifiers", an override of Character_Common's)
    # yields a second override of the same ancestor part, which REPLACES it
    # instead of adding a part. Every Kit Pet state made that way was missing
    # from the live hero (probe, 2026-11-03).
    by_name = {c.name: c for c in src.graph().components}
    overrides = [x for x in names if not regroup
                 and x in by_name and by_name[x].override is not None]
    as_new = bool(step.get("as_new"))
    if overrides and not as_new:
        verb = "is an override" if len(overrides) == 1 else "are overrides"
        raise AbilityEditError(
            f"clone: {', '.join(overrides)} {verb}"
            " of an ancestor's part; a copy would replace that part, not add one. "
            "Copy a part of the entity's own, or use `override` to change the ancestor's")
    suffix = str(step.get("suffix", f" {new_group}" if new_group else " Copy"))
    if not isinstance(rename, dict) or set(rename) - set(names):
        raise AbilityEditError(f"rename maps copied parts to new names; it names "
                               f"{', '.join(sorted(set(rename) - set(names))) or rename!r}, "
                               "which this clone does not copy")
    if as_new and overrides:
        unrenamed = [x for x in overrides if not rename.get(x) or rename.get(x) == x]
        if unrenamed:
            raise AbilityEditError(
                f"clone: as_new requires renaming {', '.join(unrenamed)} to a new name")
    ef.clone(names, rename={x: str(rename.get(x, x + suffix)) for x in names},
             group=regroup, seed=seed,
             source=None if src is ef else src, clear_override=as_new)


#: A value anim's number curve (bytes_1): a 16-byte head whose u32 at +8 is 2
#: for a plain number (0: a colour or vector, 141 of 378 hero ones) and at +12
#: the key count; per key time, number, in and out handles as (time, number)
#: points and 5 bytes (01 00 00 00 00 on most); a 14-byte tail. Times run 0..1
#: of the anim's length (value_4, seconds): Hit Vignetting's 1 -> 0 over 1 s is
#: keys (0, 1) and (1, 0), handles 0.2 either side, flat.
_CURVE_HEAD, _CURVE_KEY, _CURVE_TAIL = 16, 29, 14


def _curve(ef: EntityFile, part: str, keys, seconds) -> None:
    c = ef.component(part)
    if c.cls != "oCEntityCpntValueAnimSettings":
        raise AbilityEditError(f"curve: {part!r} is a {c.cls}, not a value anim")
    if not isinstance(keys, list) or len(keys) < 2 or not all(
            isinstance(k, list) and len(k) == 2 and all(
                isinstance(x, (int, float)) and not isinstance(x, bool) for x in k)
            for k in keys):
        raise AbilityEditError("curve needs keys = [[time, number], ...] (at least two)")
    ts = [float(k[0]) for k in keys]
    if ts != sorted(ts) or len(set(ts)) != len(ts) or ts[0] < 0 or ts[-1] > 1:
        raise AbilityEditError("curve: key times rise from 0 to 1 (a share of its length)")
    c, f, at = ef._field(part, "bytes_1")
    payload = ef.objects[c.index - 1]
    span = slice(at + f.offset, at + f.offset + f.size)
    old = bytes(payload[span])
    kind, n = struct.unpack_from("<II", old, 8)
    if kind != 2 or len(old) != _CURVE_HEAD + n * _CURVE_KEY + _CURVE_TAIL:
        raise AbilityEditError(f"curve: {part!r} animates no plain number")
    out = bytearray(old[:_CURVE_HEAD])
    struct.pack_into("<I", out, 12, len(keys))
    pts = [(float(t), float(v)) for t, v in keys]
    for i, (t, v) in enumerate(pts):
        # Straight lines: each handle a third of the way to its neighbour.
        pt, pv = pts[i - 1] if i else (t - 0.1, v)
        nt, nv = pts[i + 1] if i + 1 < len(pts) else (t + 0.1, v)
        out += struct.pack("<6f", t, v, t + (pt - t) / 3, v + (pv - v) / 3,
                           t + (nt - t) / 3, v + (nv - v) / 3) + b"\x01\x00\x00\x00\x00"
    out += old[-_CURVE_TAIL:]
    payload[span] = out                  # its length follows the key count
    if seconds is not None:
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) \
                or not 0 < seconds <= 600:
            raise AbilityEditError("curve: seconds is its length, above 0")
        ef.set_value(part, "value_4", float(seconds))


def _animatic_clip(ef: EntityFile, part: str, clip: str, *,
                   clip_lengths: dict[str, float] | None = None) -> None:
    """Swap an animatic's ``.fbx`` clip and match its duration to the clip."""
    import re

    from . import hero_frame as HF
    c = ef.component(part)
    if c.cls != "oCEntityCpntAnimaticSettings":
        raise AbilityEditError(f"{part!r} is a {c.cls}, not an animatic")
    if not clip.lower().endswith(".fbx"):
        raise AbilityEditError(f"animatic_clip: {clip!r} is not an .fbx clip path")
    old = re.search(rb"Characters\\[ -~]*?\.fbx", c.body)
    if old is None:
        raise AbilityEditError(f"{part!r} holds no animation clip path")
    HF.replace_in_slot(ef, part, old.group(0).decode(), clip)
    length = (clip_lengths or {}).get(clip) or HF.clip_length(clip)
    if length:
        HF._set_duration(ef, part, length)


def _scale_by_talent(ef: EntityFile, step: dict, seed: str) -> EntityFile:
    """Scale one or more value / multiply nodes by a talent's per-rarity factor:
    a new factor (``talent`` + ``values``), or an existing one (``factor``)."""
    from . import talent_range as TR
    targets = step["scale_by_talent"]
    nodes = [targets] if isinstance(targets, str) else [str(x) for x in targets]
    if not nodes:
        raise AbilityEditError("scale_by_talent needs at least one node to scale")
    if step.get("factor"):
        raw, factor_name = ef.to_bytes(), str(step["factor"])
    else:
        if not step.get("talent") or "values" not in step:
            raise AbilityEditError(
                "scale_by_talent needs talent = <name> and values = [...] (or factor = <part>)")
        raw, factor = TR.add_factor(ef.to_bytes(), talent=str(step["talent"]),
                                    values=step["values"], tag=str(step.get("tag") or "Attack"),
                                    percent=bool(step.get("percent", True)), seed=seed)
        factor_name = factor.name
    for node in nodes:
        raw = TR.scale_node(raw, node=node, factor=factor_name,
                            seed=f"{seed}:{node}", scope=ef.name)
    return EntityFile(raw, ef.name)


def _talent_number(ef: EntityFile, step: dict, seed: str) -> EntityFile:
    """A per-rarity number of ``talent`` (``values``, one per rarity) as the
    value node ``talent_number``, shown on the card as the next ``{N}`` of its
    description; ``flag = true`` also gives the talent its owned flag."""
    from . import entity_graph as EG
    from . import talent_add_stat as TA
    from . import talent_status as TS
    from . import talent_writer as TW

    if not step.get("talent") or "values" not in step:
        raise AbilityEditError("talent_number needs talent = <name> and values = [...]")
    talent, name = str(step["talent"]), str(step["talent_number"])
    rounded = bool(step.get("round", False))
    if rounded and step.get("percent"):
        raise AbilityEditError("talent_number: round and percent cannot both be set")
    raw = ef.to_bytes()
    if step.get("flag"):
        raw, _ = TS.add_flag(raw, talent=talent, seed=seed)
    ctl, _state, fmt = TA.card_parts(EG.parse(raw), talent)
    out = EntityFile(raw, ef.name)
    w = TW.TalentWriter(out, f"{seed}:num:{name}", f"Skill {talent}")
    sel = f"{name} Selector"
    whole = bool(step.get("int", False))
    w.value_of(name, w.rarity(sel, TW.link_to(out, ctl.name), TA.normalise_values(step["values"]),
                              whole=whole), whole=whole)
    if fmt:
        out.add_format_slot(fmt.name, sel, percent=bool(step.get("percent", False)),
                            round=rounded)
    return out


def _talent_text(ef: EntityFile, step: dict) -> None:
    """Text key ``talent_text`` shown on ``talent``'s card as the next ``{N}``
    of its description (a hero's name, as Beowulf's cards show it)."""
    import re

    from . import entity_fields as EF
    from . import entity_graph as EG
    from . import talent_add_stat as TA

    key = step.get("talent_text")
    if not isinstance(key, str) or not key or not step.get("talent"):
        raise AbilityEditError("talent_text needs a text key and talent = <name>")
    _ctl, _state, fmt = TA.card_parts(EG.parse(ef.to_bytes()), str(step["talent"]))
    if fmt is None:
        raise AbilityEditError(f"talent_text: {step['talent']!r} has no description format")
    bank = step.get("bank")
    if not bank:
        own = next((f.text for f in EF.fields(ef.component(fmt.name)) if f.name == "value_2"), "")
        m = re.match(r"text 'Text' '([^']+)'", own or "")
        if m is None:
            raise AbilityEditError(f"talent_text: {fmt.name!r} names no text bank; give bank")
        bank = m.group(1)
    ef.add_format_text_slot(fmt.name, str(bank), key)


def _owner_read(ef: EntityFile, step: dict, seed: str, files: dict[str, bytes],
                edits: dict[str, EntityFile], main: str, refs: dict[str, str] | None) -> None:
    """A get-value node ``owner_read`` in a spawned entity (the step's
    ``entity``) reading part ``node`` of its owner (``from``, default the main
    entity), walking the owner chain so a summon's child still finds the hero.
    It is switched on with the entity's other readers of that owner."""
    from . import entity_parts as P
    from . import talent_status as TS
    from . import talent_writer as TW
    from .entity_graph_edit import kind_label

    if not step.get("node"):
        raise AbilityEditError("owner_read needs node = <owner part>")
    want = str(step.get("from") or main)
    owner_stem = want if want in files else f"{main}_{want}"
    if owner_stem not in files:
        raise AbilityEditError(f"owner_read: no family entity {want!r}")
    if owner_stem == ef.name:
        raise AbilityEditError("owner_read: the entity cannot read itself as its owner")
    owner = edits.get(owner_stem) or EntityFile(files[owner_stem], owner_stem)
    t = owner.component(str(step["node"]))
    label = f"[{kind_label(t.cls)}] {owner_stem}\\" + (f"{t.group}\\" if t.group else "") + t.name
    owner_ref = (refs or {}).get(owner_stem) or hero_entity_ref(owner_stem)
    name = str(step["owner_read"])
    TW.TalentWriter(ef, seed, "").reader(name, owner_ref, P.Link(t.guid, label),
                                         owners=(0,), walk_owners=True)
    have = {c.name for c in ef.graph().components}
    init = (TS.startup_state(ef.graph(), owner_ref, but=name)
            or next((n for n in ("Child Event Initialize", "Event Initialize", "Event Init")
                     if n in have and _is_startup_state(ef, n)),
                    None))
    if init is None:
        raise AbilityEditError(f"owner_read: {ef.name} has no start-up state to switch "
                               f"{name!r} on")
    ef.insert_ref(init, "activates", 0, name)


def _is_startup_state(ef: EntityFile, name: str) -> bool:
    """``name`` is a state with an ``activates`` list (a fallback picked by
    name alone could be an event or a tester of that name)."""
    from . import entity_fields as EF
    c = ef.component(name)
    return (c.cls == "oCEntityCpntStateSettings"
            and any(f.name == "activates" for f in EF.fields(c)))


#: Character_Common values the level steps read, kept together so a game patch
#: that moves one is a one-line fix (tests/test_ability_edit_ops.py checks them
#: against Character_Common). (GUID hex, link label.)
LEVEL_DAMAGE = ("351a83c831da0b4ebd0716d89160d84d",
                r"[Value] Character_Common\Base\Level Damage")
#: What feeds Level Damage, and what every shipped hero file links for its own
#: damage (Carmilla's and Merlin's bleed too); none links Level Damage itself.
LEVEL_DAMAGE_SELECTOR = ("f76dcd1af6744e48b1ec10441040048c",
                         r"[Value Selector] Character_Common\Base\Level Damage Selector")
XP_LEVEL = ("81e2538eaf800d4a894aa88ffec17b03",          # an int value
            r"[Value] Character_Common\Base\Current XP Level")


def _link(shared: tuple[str, str]):
    from . import entity_parts as P
    return P.Link(bytes.fromhex(shared[0]), shared[1])


def _is_hero_file(ef: EntityFile) -> bool:
    """A hero's own entity file: the only kind that holds ability controllers
    (a projectile, bomb or summon it spawns holds none)."""
    return any(x.cls == "oCDtEntityCpntAbilityControllerSettings"
               for x in ef.graph().components)


def _scale_with_level(ef: EntityFile, target: str, ratio: float, seed: str) -> None:
    """Make ``target``'s amount/value equal ``ratio * owner's Level Damage``."""
    from . import entity_parts as P
    from . import talent_add_stat as TA
    from . import talent_range as TR
    from . import talent_writer as TW

    c = ef.component(target)
    slot = 1 if c.cls == "oCEntityCpntModifierSettings" else 0
    if _is_hero_file(ef):
        # The hero reads its own level damage, as shipped heroes do. The owner
        # reader below is for an entity the hero SPAWNS: from the hero itself
        # its walk reaches the player entity, finds no Hero_Common and reads 0,
        # which made a frame hero's Bleed and Poison tick for 0 (observed
        # 2026-12-11: applied, ticking every 0.5 s, no damage).
        w = TW.TalentWriter(ef, f"{seed}:level:{target}", c.group)
        ratio_link = w.add(TW._VALUE, f"{target} Level Ratio",
                           {"value": P.Num.f32(ratio), "flag": 0}, flags=0x101)
        scaled_name = f"{target} Level Scaled"
        w.multiply(scaled_name, _link(LEVEL_DAMAGE_SELECTOR),
                   ef.F32_ACCESSOR["oCEntityCpntValueSelectorSettings"],
                   ratio_link, TW.READ_VALUE, group=c.group)
        ef.source_value(target, slot, scaled_name)
        if TR._activate_before(ef, target, [scaled_name]) == 0:
            startup = TA._startup_state(ef)
            if startup is not None:
                ef.add_ref(startup, "activates", scaled_name)
        return
    reader_name = "Owner Level Damage"
    if not any(x.name == reader_name for x in ef.graph().components):
        TW.TalentWriter(ef, f"{seed}:level-dmg", "").reader(
            reader_name, r"Heroes\Hero_Common\Hero_Common.entity.ot",
            _link(LEVEL_DAMAGE), owners=(0,), walk_owners=True)
        startup = TA._startup_state(ef)
        if startup is not None:
            ef.insert_ref(startup, "activates", 0, reader_name)
    w = TW.TalentWriter(ef, f"{seed}:level:{target}", c.group)
    ratio_link = w.add(TW._VALUE, f"{target} Level Ratio",
                       {"value": P.Num.f32(ratio), "flag": 0}, flags=0x101)
    scaled_name = f"{target} Level Scaled"
    w.multiply(scaled_name, TW.link_to(ef, reader_name),
               ef.F32_ACCESSOR["oCEntityCpntGetValueSettings"],
               ratio_link, TW.READ_VALUE, group=c.group)
    ef.source_value(target, slot, scaled_name)
    if TR._activate_before(ef, target, [scaled_name]) == 0:
        startup = TA._startup_state(ef)
        if startup is not None:
            ef.add_ref(startup, "activates", scaled_name)


def _level_linear(ef: EntityFile, target: str, per_level: float, base: float,
                  seed: str) -> None:
    """Make ``target``'s amount / value ``base + per_level * Current XP Level``
    (the hero's level, read from Character_Common)."""
    from . import entity_parts as P
    from . import talent_add_stat as TA
    from . import talent_range as TR
    from . import talent_writer as TW

    c = ef.component(target)
    slot = 1 if c.cls == "oCEntityCpntModifierSettings" else 0
    w = TW.TalentWriter(ef, f"{seed}:lvl-lin:{target}", c.group)
    per = w.add(TW._VALUE, f"{target} Per Level",
                {"value": P.Num.f32(per_level), "flag": 0}, flags=0x101)
    mul_name, sum_name = f"{target} Level Mul", f"{target} Level Linear"
    mul = w.multiply(mul_name, _link(XP_LEVEL), ef.INT_ACCESSOR["oCEntityCpntValueSettings"],
                     per, TW.READ_VALUE, group=c.group, a_num=P.Num.int(0))
    w.sum_op(sum_name, base,
             terms=[(mul, ef.F32_ACCESSOR["oCEntityCpntValueOperationsSettings"])],
             group=c.group)
    ef.source_value(target, slot, sum_name)
    if TR._activate_before(ef, target, [mul_name, sum_name]) == 0:
        startup = TA._startup_state(ef)
        if startup is not None:
            ef.add_ref(startup, "activates", mul_name)
            ef.add_ref(startup, "activates", sum_name)


def _add_status(ef: EntityFile, step: dict, seed: str) -> None:
    """Damage records (``add_status``, one or a list) also put ``status`` on
    whoever they hit while ``switch`` is on, for ``talent``: every status
    through ``talent_status.DONORS`` (Marked with its own ``duration``), or a
    custom ``"<mod id>:<Name>"`` (``duration``, optional ``amount``). A damage
    over time (Bleed, Poison) takes ``status_damage`` (the units of a hit's
    ``damage``) and an optional ``duration``."""
    from . import talent_status as TS
    if not step.get("status") or not step.get("switch") or not step.get("talent"):
        raise AbilityEditError("add_status needs status, switch and talent")
    raw_targets = step["add_status"]
    targets = [raw_targets] if isinstance(raw_targets, str) else [str(x) for x in raw_targets]
    status = str(step["status"])
    donor, donor_raw = TS.donor_of(status)
    for dmg in targets:
        TS.add_status(ef, donor, donor_raw, damage=dmg, status=status,
                      switch=str(step["switch"]), talent=str(step["talent"]), seed=seed,
                      duration=step.get("duration"), amount=step.get("amount"),
                      dot_damage=step.get("status_damage"))


def _swap_node(ef: EntityFile, step: dict, read) -> list[bytes]:
    """The GUIDs a link to ``swap_ref``'s ``node`` may carry: its own and, for
    an override, the GUID of the part it overrides, which is what shipped
    links name (#577: Beowulf's "Secondary Ability Wind Fx Selector"
    overrides Hero_Beowulf_FX's, and his states link to that one). A part only
    the hero's ``_FX`` file has gets an error giving the ``from`` to write."""
    src = _source(ef, step, read)
    node = str(step["node"])
    try:
        c = src.component(node)
        return [c.guid, *([c.override.guid] if c.override is not None
                          and any(c.override.guid) else [])]
    except EntityEditError:
        if src is ef or not src.name.startswith("Hero_"):
            raise
        fx_ref = f"Heroes\\{src.name}\\{src.name}_FX.entity.ot"
        raw = read(fx_ref)
        if raw is not None and any(c.name == node for c in EntityFile(
                raw, f"{src.name}_FX").graph().components):
            raise AbilityEditError(
                f"swap_ref: {node!r} is in {src.name}_FX, not {src.name}: write "
                f"from = \"Heroes/{src.name}/{src.name}_FX\"") from None
        raise


def _source(ef: EntityFile, step: dict, read) -> EntityFile:
    """The entity a step copies from: ``from`` (a hero or an entity path), or
    the one it edits."""
    if not step.get("from"):
        return ef
    ref = source_entity_ref(str(step["from"]))
    raw = read(ref)
    if raw is None:
        raise AbilityEditError(f"no entity {ref}")
    return EntityFile(raw, ref.rsplit("\\", 1)[-1][:-len(".entity.ot")])


def _list_entry(ef: EntityFile, spec: str, what: str) -> tuple[str, str, int | None]:
    """``Part.field[i]`` (or ``Part.field``) -> part, field, i."""
    part, _, fld = spec.rpartition(".")
    if not part:
        raise AbilityEditError(f"{what} names 'Part.field[i]' (an id list entry)")
    fld, _, idx = fld.partition("[")
    if not idx:
        return part, fld, None
    try:
        return part, fld, int(idx.rstrip("]"))
    except ValueError:
        raise AbilityEditError(f"{what} = {spec!r}: the index must be a number") from None


def _list_ids(ef: EntityFile, part: str, fld: str) -> list[int]:
    from . import entity_fields as EF
    c = ef.component(part)
    f = EF.named(c, fld)
    if f is None:
        raise AbilityEditError(f"{part!r} has no field {fld!r}")
    pad, tail = id_list_bounds(c, f)
    n = int.from_bytes(c.body[f.offset + pad:f.offset + pad + 4], "little")
    if f.size != pad + 4 + 4 * n + tail:
        raise AbilityEditError(f"{part}.{fld} is not an id list")
    return [int.from_bytes(c.body[f.offset + pad + 4 + 4 * i:f.offset + pad + 8 + 4 * i], "little")
            for i in range(n)]


def _donor(ef: EntityFile, step: dict, read, part: str, fld: str) -> tuple[EntityFile, int, dict]:
    """The sub-object a step copies and its re-pointed links: ``donor =
    'Part.field[i]'`` in ``from`` (or this entity), else entry ``donor_index``
    of the edited list itself. ``replace_ref`` keys are the donor's part names,
    values this entity's."""
    src = _source(ef, step, read)
    if step.get("donor") is not None:
        dpart, dfld, i = _list_entry(src, str(step["donor"]), "donor")
        if i is None:
            raise AbilityEditError("donor names one entry: 'Part.field[i]'")
    elif src is ef:
        dpart, dfld, i = part, fld, step.get("donor_index")
    else:
        raise AbilityEditError("copying from another entity needs donor = 'Part.field[i]'")
    ids = _list_ids(src, dpart, dfld)
    if isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < len(ids):
        raise AbilityEditError(f"donor: {dpart}.{dfld} has entries 0..{len(ids) - 1}")
    refs = {src.component(str(old)).guid: str(new)
            for old, new in (step.get("replace_ref") or {}).items()}
    return src, ids[i], refs


def _add_subobject(ef: EntityFile, step: dict, read) -> None:
    """Append a copy of a sub-object (``_donor``) to id list ``Part.field``."""
    part, fld, i = _list_entry(ef, str(step["add_subobject"]), "add_subobject")
    if i is not None:
        raise AbilityEditError("add_subobject appends: name the list, 'Part.field'")
    src, obj, refs = _donor(ef, step, read, part, fld)
    ef.add_subobject(part, fld, src, obj, refs=refs)


def _replace_subobject(ef: EntityFile, step: dict, read) -> None:
    """Put a copy of a sub-object (``_donor``) in place of entry
    ``Part.field[i]``: same list position, so whatever selects that entry
    (an Fx selector's slot) now gets the copy."""
    part, fld, i = _list_entry(ef, str(step["replace_subobject"]), "replace_subobject")
    if i is None:
        raise AbilityEditError("replace_subobject names one entry: 'Part.field[i]'")
    src, obj, refs = _donor(ef, step, read, part, fld)
    ef.replace_subobject(part, fld, i, src, obj, refs=refs)


def _override(ef: EntityFile, step: dict, seed: str, read,
              aliases: dict[bytes, str] | None = None) -> dict[bytes, str]:
    """Give this entity its own version of an ANCESTOR's part: a copy marked as
    that part's override, so the engine builds it INSTEAD of the ancestor's
    (a plain clone would be a second part built next to it). ``from`` is the
    ancestor; ``set`` steps then change the copy."""
    from .entity_check import _ancestors
    from .entity_graph_edit import kind_label
    name = str(step["override"])
    if not step.get("from"):
        raise AbilityEditError("override needs from = the ancestor entity that has the part")
    src = _source(ef, step, read)
    hits = [c for c in src.graph().components if c.name == name]
    if len(hits) != 1:
        raise AbilityEditError(f"override: {src.name} has {len(hits)} parts named {name!r}")
    anc = hits[0]
    ancestors = _ancestors(ef.to_bytes(), read, aliases)
    target = anc.override.guid if anc.override is not None else anc.guid
    if anc.override is None and ancestors.get(anc.guid) != src.name:
        raise AbilityEditError(f"override: {src.name} is not an ancestor of {ef.name}; "
                               "an override of it would never apply")
    if anc.override is not None and target not in ancestors:
        raise AbilityEditError(f"override: {src.name}'s {name!r} overrides {anc.override.path}, "
                               f"which is not an ancestor of {ef.name}")
    # An override of an override targets the ROOT part: 1638 shipped nested
    # overrides do, 84 name the intermediate one. Older mods wrote the
    # intermediate GUID, so a part overriding either counts as a duplicate.
    if any(c.name == name or (c.override and c.override.guid in (target, anc.guid))
           for c in ef.graph().components):
        raise AbilityEditError(f"override: {ef.name} already has a part {name!r} "
                               "(set it directly)")
    loose: dict[bytes, str] = {}
    if src.name not in set(ancestors.values()):
        # A donor's part keeps its links as they are; any that name the donor's
        # own parts bind to nothing here unless a later step re-points them
        # (apply checks after the last step).
        own = {c.guid for c in ef.graph().components}
        loose = {r.guid: r.path for r in anc.refs
                 if r.guid != bytes(16) and r.guid not in own and r.guid not in ancestors}
    ef.clone([name], rename={name: name}, seed=seed, source=src)
    if anc.override is not None:
        ef.set_override(name, anc.override.guid, anc.override.path)
    else:
        path = anc.path if anc.group else anc.name
        ef.set_override(name, anc.guid, f"[{kind_label(anc.cls)}] {src.name}\\{path}")
    return loose


def _retarget(ef: EntityFile, step: dict, read) -> None:
    """Point ``retarget``'s link into another entity at ``node``
    (``<entity ref>|<part name>``): its links of that node's kind that lead
    outside this file move there (a spawner value's ``target_value``)."""
    from . import entity_graph as EG
    from .entity_graph_edit import kind_label
    ref, _, name = str(step.get("node") or "").partition("|")
    ref_path = source_entity_ref(ref) if ref and name else ""
    raw = read(ref_path) if ref_path else None
    if raw is None:
        raise AbilityEditError(f"retarget: no entity {ref!r} (node is '<entity>|<part>')")
    stem = ref_path.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
    hits = [c for c in EG.parse(raw, stem).components if c.name == name]
    if len(hits) != 1:
        raise AbilityEditError(f"retarget: {stem} has {len(hits)} parts named {name!r}")
    node = hits[0]
    kind = kind_label(node.cls)
    label = f"[{kind}] {stem}\\" + (f"{node.group}\\" if node.group else "") + node.name
    # `Part.field` names the link (a spawner value's `target_value`): whatever
    # it holds now, inside this file or out, moves. Plain `Part`: its links of
    # that kind (or `from_kind` when moving between compatible 3d node types)
    # leading outside this file.
    pname, _, fld = str(step["retarget"]).partition(".")
    part = ef.component(pname)
    if fld:
        # Written whatever it held: a spawner value's target can be empty.
        from .hero_kit import point
        point(ef, pname, fld, node.guid, label)
        return
    src_kind = str(step.get("from_kind") or kind)
    mine = {c.guid for c in ef.graph().components}
    prefix = f"[{src_kind}] "
    old = [r.guid for r in part.refs if r.guid not in mine and r.path.startswith(prefix)]
    # The link can also sit in a sub-object the part owns (an FX's emitter):
    # gather from both places, since a direct match must not hide the emitter's.
    from . import entity_graph as EG
    classes = [c.name for c in ef.cf.classes]
    subobjects = False
    if "oCEntityCpntPicker" in classes:
        picker_cls = classes.index("oCEntityCpntPicker")
        for o in sorted(ef.subtree({part.index - 1})):
            found = [r.guid for _, r in EG._pickers(bytes(ef.objects[o]), picker_cls)
                     if r.guid not in mine and r.path.startswith(prefix)]
            old.extend(found)
            subobjects = subobjects or bool(found)
    old = list(dict.fromkeys(old))
    if not old:
        raise AbilityEditError(f"retarget: {part.name!r} has no outside {src_kind} link to move")
    acc = ef.VEC3_ACCESSOR.get(node.cls) if src_kind != kind else None
    for g in dict.fromkeys(old):
        ef.retarget_external(part.name, g, node.guid, label,
                             subobjects=subobjects, cross_kind=src_kind != kind,
                             accessor=acc)
