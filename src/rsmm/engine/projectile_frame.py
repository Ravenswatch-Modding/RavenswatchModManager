"""A projectile written from data: an empty entity of the hero's own on the
engine's generic hero projectile, its slots filled from the shared base.

The way ``hero_frame`` writes a hero on ``Hero_Common`` instead of copying a
hero, this writes a projectile on ``Projectile_Model\\Hero_Projectile_Model``
(physics, hit, piercing, damage, despawn, network) instead of copying a shipped
projectile (the builder used to start from Red's ``Hero_Red_Projectile_Spike``
and keep its sounds). Every part it carries is one of the shared base's own
slots, overridden:

* ``Mesh``: the mod's cooked mesh and material, a size and a pitch (a model
  authored flying along +Y is turned onto the flight axis by a quarter turn
  about X, as every shipped thrown prop is);
* ``Projectile Attack Selector``: the piercing attack (passes through and hits
  each enemy once) or the plain one (stops at the first hit);
* ``Lifetime Duration``: seconds before it expires;
* ``Splash Value`` / ``Splash Radius``: ``splash`` m of area damage where it
  hits, the base's own splash (Piper's Big Shots switches it on the same way:
  Splash Value 1, a radius); 0 leaves it off;
* ``Alive Fx Default`` / ``Impact Fx Default``: the effect it trails while
  flying and bursts with when it lands, each an ``oCEntityCpntFxSetup``
  sub-object naming one ``.vfx.ot`` (the trail's own written as a copy of the
  base's impact setup, flagged looping).

Byte layouts were read off the base and Red's spike (the only differences are
those fields); ``tests/test_projectile_frame.py`` holds them.
"""

from __future__ import annotations

import math
import struct

from . import cooked
from . import entity_fields as EF
from . import entity_graph as EG
from . import entity_parts as P
from . import hero_frame as HF
from .entity_graph_edit import EntityEditError, EntityFile
from .item_effect import _locator_3d

MODEL = "Projectile_Model\\Hero_Projectile_Model.entity.ot"
BASE = "Projectile_Model\\Projectile_Model.entity.ot"
#: The base's own impact effect (what a projectile with no impact of its own shows).
BASE_IMPACT = "Settings\\FX\\Common_FX\\Basic_Impact_01.vfx.ot"
_BASE_MESH, _BASE_MAT = "Shapes\\Sphere1.fbx", "Dt_GreyColor.mat.ot"
_SAMPLES = "samples"
#: A shipped thrown prop's mesh pitch (Red's spike: pi/2 about X) and size.
PITCH, SIZE = math.pi / 2, 1.5
FIELDS = {"model", "albedo", "mra", "normal", "scale", "lifetime", "trail", "impact",
          "pierce", "size", "pitch", "splash", "width", "gain", "gain_on", "homing",
          "follow", "return_after", "boomerang"}
WIDTH_RANGE = (0.1, 20.0)


class ProjectileError(ValueError):
    pass


def _value_field(ef: EntityFile, part: str, name: str) -> tuple[bytearray, int, int]:
    """(part bytes, start, size) of field ``name`` in ``part``."""
    c = ef.component(part)
    f = EF.named(c, name)
    if f is None:
        raise ProjectileError(f"{part!r} has no field {name!r}")
    p = ef.objects[c.index - 1]
    return p, len(p) - len(c.body) + f.offset, f.size


def _swap_resource(ef: EntityFile, part: str, old: tuple[str, str], new: tuple[str, str]) -> None:
    c = ef.component(part)
    p = ef.objects[c.index - 1]
    o = P._lstr(old[0]) + P._lstr(old[1])
    head = len(p) - len(c.body)
    at = c.body.find(o)
    if at < 0 or c.body.find(o, at + 1) >= 0:
        raise ProjectileError(f"{part!r}: no single {old[1]!r}")
    p[head + at:head + at + len(o)] = P._lstr(new[0]) + P._lstr(new[1])


#: A value picker's float sits 25 bytes in (begin, class, 00, begin, class,
#: type, unit); a transform group is a u32 "set" flag and four pickers (x, y,
#: z, then a vec3 one of 45 bytes): the second group is the euler rotation.
_PICK_F32, _GROUP = 37, 4 + 37 * 3 + 45


def _set_pitch(ef: EntityFile, radians: float) -> None:
    p, at, size = _value_field(ef, "Mesh", "obj_3")
    g2 = at + 8 + _GROUP                         # past the object head + translation
    if g2 + 4 + _PICK_F32 > at + size or p[g2 + 4:g2 + 8] != cooked.MARK_BEGIN:
        raise ProjectileError("the Mesh transform is not laid out as the base's")
    struct.pack_into("<I", p, g2, 1 if radians else 0)
    v = g2 + 4 + 25
    (t,) = struct.unpack_from("<I", p, v - 8)
    if t != 0:                                   # union type 0 = f32
        raise ProjectileError("the Mesh rotation X is not a float")
    struct.pack_into("<f", p, v, radians)


#: Which button's damage a hit of the projectile counts as (the hero's
#: ``hero_ability.DAMAGE_TYPE``: attack 0, power 1, special 2, defense 3,
#: trait 4, ultimate 5, dash 6). The base's selector is a constant 0, so every
#: projectile counted as a BASIC attack and the talents of the button that
#: fired it never reached it (audit 2026-11-16). 11 of 15 shipped hero
#: projectiles override it with their own constant (Carmilla's power orb 1,
#: her bats 3, Beowulf's ultimate fireball 5).
_TYPE_SELECTOR = "Modifier Type Selector"
#: Where the selector's one entry keeps its int, in the record body: the
#: value union's type word (1 = int), its unit word, then the number.
_TYPE_AT = 74


def _set_modifier_type(ef: EntityFile, base: EntityFile, value: int) -> None:
    import struct
    HF.fill_slot(ef, base, _TYPE_SELECTOR)
    c = ef.component(_TYPE_SELECTOR)
    p = ef.objects[c.index - 1]
    at = len(p) - len(c.body) + _TYPE_AT
    if struct.unpack_from("<I", p, at)[0] != 1:
        raise ProjectileError(f"{_TYPE_SELECTOR}: its entry is not an int where expected "
                              "(the base's layout changed)")
    struct.pack_into("<i", p, at + 8, value)


def _set_float(ef: EntityFile, part: str, name: str, value: float) -> None:
    p, at, size = _value_field(ef, part, name)
    if size != _PICK_F32 or struct.unpack_from("<I", p, at + 17)[0] != 0:
        raise ProjectileError(f"{part}.{name} is not a plain float")
    struct.pack_into("<f", p, at + 25, value)


def _fx_ids(ef: EntityFile, part: str) -> list[int]:
    p, at, _size = _value_field(ef, part, "bytes_1")
    (n,) = struct.unpack_from("<I", p, at)
    return list(struct.unpack_from(f"<{n}I", p, at + 4))


_M, _E = cooked.MARK_BEGIN, cooked.MARK_END


def _as_trail(obj: bytearray) -> None:
    """An impact setup turned into a trail's, the two differences between
    Red's spike's own pair: the impact's orientation reads the hit
    (``[Dt Damage] Projectile_Model\\Damage``) and its effect is drawn at
    scale 2; a trail has neither (flag 0, plain picker / 1.0)."""
    import re
    b = bytes(obj)
    # Both pickers that read the hit (position, then rotation): each made a
    # plain picker, the position's "set" flag before it cleared.
    linked = re.compile(rb"(\x01\x00\x00\x00)?" + re.escape(_M) + rb"(....)\x01\x00"
                        + re.escape(_M) + rb"....(.{16})(....)\[Dt Damage\] "
                        rb"Projectile_Model\\Damage" + re.escape(_E) + rb"....", re.S)
    hits = list(linked.finditer(b))
    if len(hits) != 2:
        raise ProjectileError(f"the impact setup reads the hit {len(hits)} times, not twice")
    for m in reversed(hits):
        flag = b"\x00\x00\x00\x00" if m.group(1) else b""
        b = b[:m.start()] + flag + _M + m.group(2) + b"\x00" + b[m.end():]
    scale = re.compile(re.escape(b"\x01\x00\x00\x00" + _M) + rb"(....)\x00" + re.escape(_M)
                       + rb"(....)\x00\x00\x00\x00\x00\x00\x00\x00" + re.escape(
                           struct.pack("<f", 2.0)), re.S)
    m = scale.search(b)
    if m is not None:                    # Red's impact; the base's draws at 1 already
        b = (b[:m.start()] + b"\x00\x00\x00\x00" + _M + m.group(1) + b"\x00" + _M + m.group(2)
             + bytes(8) + struct.pack("<f", 1.0) + b[m.end():])
    obj[:] = b


def _set_fx(ef: EntityFile, part: str, setup: int | None, vfx: str, *,
            looping: bool) -> None:
    """``part`` showing ``vfx``: its setup sub-object repointed, or, for a part
    with none (the base's trail), a copy of ``setup`` made its own."""
    ids = _fx_ids(ef, part)
    if not ids:
        if setup is None:
            raise ProjectileError(f"{part!r} has no effect setup to copy")
        ef.objects.append(bytearray(ef.objects[setup]))
        new = len(ef.objects) - 1
        if looping:
            _as_trail(ef.objects[new])
        p, at, size = _value_field(ef, part, "bytes_1")
        p[at:at + size] = struct.pack("<II", 1, new)
        ids = [new]
    obj = ef.objects[ids[0]]
    # u32 class index, then the resource: root ("FX") and path, each u32 + bytes.
    (n,) = struct.unpack_from("<I", obj, 4)
    if bytes(obj[8:8 + n]) != b"FX":
        raise ProjectileError(f"{part!r}: its setup does not name an FX resource")
    (m,) = struct.unpack_from("<I", obj, 8 + n)
    obj[8 + n:12 + n + m] = P._lstr(vfx)
    # The byte after the path: 1 = plays once (impact), 0 = keeps playing (trail).
    flag_at = 12 + n + len(vfx.encode("latin-1"))
    if obj[flag_at] not in (0, 1):
        raise ProjectileError(f"{part!r}: its setup is not laid out as the base's")
    obj[flag_at] = 0 if looping else 1
    if looping:
        _trail_tuning(obj, flag_at)


#: A trail's own settings after its path, as Red's spike trail sets them where
#: an impact differs (offsets from the byte after the path; the layout after
#: the path holds no strings): a mode 0 (follows its owner; an impact's 2
#: stays where it burst), a switch on, and a 0.25 s float (its fade).
_TRAIL_AT = {204: (2, 0), 414: (0, 1)}
_TRAIL_FADE_AT = 517


def _trail_tuning(obj: bytearray, flag_at: int) -> None:
    for off, (was, now) in _TRAIL_AT.items():
        if obj[flag_at + off] not in (was, now):
            raise ProjectileError("the trail setup is not laid out as the base's")
        obj[flag_at + off] = now
    at = flag_at + _TRAIL_FADE_AT
    if struct.unpack_from("<f", obj, at)[0] not in (0.0, 0.25):
        raise ProjectileError("the trail setup's fade is not where the base keeps it")
    struct.pack_into("<f", obj, at, 0.25)


def parse_width(raw, what: str = "width") -> float | None:
    """Validate path-hit sweep ``width`` (0.1..20 m) on a projectile."""
    if raw is None:
        return None
    lo, hi = WIDTH_RANGE
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not lo <= raw <= hi:
        raise ProjectileError(f"{what} is {lo:g}..{hi:g} m")
    return float(raw)


def build(read, *, stem: str, mesh: str, material: str, lifetime: float = 1.0,
          trail: str = "", impact: str = "", pierce: bool = True,
          size: float = SIZE, pitch: float = PITCH, modifier_type: int | None = None,
          splash: float = 0.0, width: float | None = None, notify: str = "",
          notify_once: bool = False, homing: dict[str, float] | None = None,
          follow: bool = False, return_after: float | None = None,
          boomerang: dict[str, float] | None = None) -> bytes:
    """The projectile entity ``stem`` (cooked bytes). ``read`` reads a shipped
    entity by reference; ``mesh``/``material`` are cooked 3D paths of the
    mod's own; ``trail``/``impact`` name ``.vfx.ot`` effects (an empty trail
    flies bare; an empty impact keeps the base's). ``notify``: a named event
    its owner (the hero) is sent each time it lands on a character, or with
    ``notify_once`` only on its damage record's first hit. ``homing``: parsed
    range/turn/speed steering toward nearby enemies in flight."""
    if not isinstance(follow, bool):
        raise ProjectileError("follow is true or false")
    if return_after is not None and (type(return_after) not in (int, float)
                                     or not 0.05 <= return_after < lifetime):
        raise ProjectileError("return_after is at least 0.05 s and below lifetime")
    if boomerang is not None:
        boomerang = parse_boomerang(boomerang)
        if boomerang is not None and boomerang["after"] >= lifetime:
            raise ProjectileError("boomerang.after is below lifetime")
    if sum((bool(homing), follow, return_after is not None, bool(boomerang))) > 1:
        raise ProjectileError("choose one of homing, follow, return_after or boomerang")
    raw_base, raw_model = read(BASE), read(MODEL)
    if raw_base is None or raw_model is None:
        raise ProjectileError("the shared projectile base is not readable (no install or mirror)")
    base = EntityFile(raw_base, "Projectile_Model")
    model = EntityFile(raw_model, "Hero_Projectile_Model")
    ef = EntityFile(HF.main_frame(MODEL, HF.guid(stem, "projectile")), stem)
    try:
        HF.fill_slot(ef, base, "Lifetime Duration", value=float(lifetime))
        if modifier_type is not None:
            _set_modifier_type(ef, base, int(modifier_type))
        HF.fill_slot(ef, base, "Mesh")
        _swap_resource(ef, "Mesh", (_SAMPLES, _BASE_MESH), ("3D", mesh))
        if material:                     # else the base's plain grey
            _swap_resource(ef, "Mesh", (_SAMPLES, _BASE_MAT), ("3D", material))
        _set_float(ef, "Mesh", "value_10", float(size))
        _set_pitch(ef, float(pitch))
        HF.fill_slot(ef, base, "Projectile Attack Selector")
        if pierce:
            plain = base.component("Projectile Attack")
            pier = model.component("Piercing Projectile Attack")
            c = ef.component("Projectile Attack Selector")
            p = ef.objects[c.index - 1]
            old = plain.guid + P._lstr(
                "[Gpn Projectile Attack] Projectile_Model\\Projectile Attack")
            new = pier.guid + P._lstr(
                "[Gpn Projectile Attack] Hero_Projectile_Model\\Piercing Projectile Attack")
            if bytes(p).count(old) != 1:
                raise ProjectileError("the attack selector does not name the plain attack once")
            p[:] = bytes(p).replace(old, new)
        width_val = parse_width(width, f"projectile {stem}.width")
        if width_val is not None:
            HF.fill_slot(ef, base, "Projectile Attack Width", value=width_val)
        if splash < 0:
            raise ProjectileError(f"projectile {stem}: splash is a radius in m (0: none)")
        if splash:
            HF.fill_slot(ef, base, "Splash Value", value=1.0)
            HF.fill_slot(ef, base, "Splash Radius", value=float(splash))
        HF.fill_slot(ef, base, "Impact Fx Default")
        setup = _fx_ids(ef, "Impact Fx Default")[0]
        if impact:
            _set_fx(ef, "Impact Fx Default", None, impact, looping=False)
        HF.fill_slot(ef, base, "Alive Fx Default")
        if trail:
            _set_fx(ef, "Alive Fx Default", setup, trail, looping=True)
            # Red's trail part: not stopped on hit / on death (values 2, 3).
            for name in ("value_2", "value_3"):
                pp, at, _sz = _value_field(ef, "Alive Fx Default", name)
                if struct.unpack_from("<I", pp, at + 17)[0] == 2:     # bool union
                    pp[at + 25] = 0
        if notify:
            _notify_owner(ef, base, read, notify, once=notify_once, seed=f"{stem}:notify")
        if homing:
            _homing(ef, base, read, homing, seed=f"{stem}:homing")
        elif boomerang:
            _boomerang(ef, base, boomerang, seed=f"{stem}:boomerang")
        elif follow:
            _follow(ef, base, seed=f"{stem}:steering")
        elif return_after is not None:
            _return(ef, base, read, return_after, seed=f"{stem}:steering")
    except (HF.FrameError, EntityEditError) as e:
        raise ProjectileError(f"projectile {stem}: {e}") from e
    return ef.to_bytes()


#: The base's empty hook, run by its damage record on every landing on a
#: character (Projectile_Model "Event On Impact Character" activates it).
IMPACT_HOOK = "Child Event On Impact Character"
#: Geppetto's dummy's sender: a named event sent to the entity's owner (the
#: same donor as ability_edit's ``notify_owner``).
NOTIFY_FROM = "Heroes\\Hero_Geppetto\\Hero_Geppetto_Dummy.entity.ot"
NOTIFY_DONOR = "Owner DUMMY_DESTROYED Event Sender"


#: ``once``: every landing switches on this lasting state, which runs the
#: sender. Switching on a state already on does nothing, so only a shot's
#: first landing sends; the state goes with the shot. The damage record's
#: first-hit output (ref_41) is no guard here: a projectile's record fired it
#: on every landing (8 Beans x 2 enemies = 16 gains, in game 2026-12-12).
ONCE = "Owner Notify Once"


def empty_state(ef: EntityFile, read, name: str, *, seed: str) -> None:
    """A one-frame state of ``ef``'s own with nothing on it yet (the shared
    base's empty "Event On Post Impact")."""
    raw = read(BASE)
    if raw is None:
        raise ProjectileError("the shared projectile base is not readable")
    base = EntityFile(raw, "Projectile_Model")
    src = base.component("Event On Post Impact")
    ef.clone([src.path], rename={src.name: name}, group={src.group: "Owner Notify"},
             seed=seed, source=base)


def lasting_state(ef: EntityFile, read, name: str, *, seed: str) -> None:
    """:func:`empty_state`, but one that stays on once switched on (``ONCE``)."""
    empty_state(ef, read, name, seed=seed)
    ef.set_flags(name, ef.component(name).flags & ~EG.EVENT_FLAG)


def owner_sender(ef: EntityFile, read, event: str, *, seed: str) -> str:
    """Add the part that sends named event ``event`` to the entity's owner each
    time it is switched on; returns its name."""
    raw = read(NOTIFY_FROM)
    if raw is None:
        raise ProjectileError("Geppetto's dummy (the owner sender) is not readable")
    donor = EntityFile(raw, "Hero_Geppetto_Dummy")
    part = f"Owner {event} Sender"
    src = donor.component(NOTIFY_DONOR)
    ef.clone([src.path], rename={NOTIFY_DONOR: part}, group={src.group: "Owner Notify"},
             seed=seed, source=donor)
    ef.set_value(part, "event", event)
    return part


def _notify_owner(ef: EntityFile, base: EntityFile, read, event: str, *, once: bool,
                  seed: str) -> None:
    """Each landing on a character sends named event ``event`` to the owner
    (``once``: only the damage record's first hit)."""
    hook = HF.fill_slot(ef, base, IMPACT_HOOK)
    if once:
        lasting_state(ef, read, ONCE, seed=f"{seed}:once")
        ef.add_ref(hook, "activates", ONCE)
        hook = ONCE
    ef.add_ref(hook, "activates", owner_sender(ef, read, event, seed=seed))


#: Homing steering in flight (Row 22 #674): Carmilla's bat projectile pairs a
#: GpnTargetComputer (traversing enemies within Target Radius) with a LookAt3d
#: and BasicMove, activated on the base's Child State Alive hook.
HOMING_FROM = "Heroes\\Hero_Carmilla\\Hero_Carmilla_Bat_Projectile.entity.ot"
HOMING_PARTS = ("Target Radius", "Target Traverser", "Target Computer",
                "Target Look At Dir Selector", "Target Look At", "Move")
HOMING_DEFAULTS = {"range": 15.0, "turn": 360.0, "speed": 15.0}
HOMING_RANGES = {"range": (1.0, 50.0), "turn": (10.0, 1440.0), "speed": (1.0, 100.0)}


def parse_homing(raw, what: str = "homing") -> dict[str, float] | None:
    """Parse ``homing = true | { range, turn, speed }`` into float settings."""
    if raw is None or raw is False:
        return None
    if raw is True:
        return dict(HOMING_DEFAULTS)
    if not isinstance(raw, dict) or set(raw) - set(HOMING_DEFAULTS):
        keys = ", ".join(HOMING_DEFAULTS)
        raise ProjectileError(f"{what}: true, false, or {{ {keys} }}")
    out = dict(HOMING_DEFAULTS)
    for key, (lo, hi) in HOMING_RANGES.items():
        if key not in raw:
            continue
        v = raw[key]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise ProjectileError(f"{what}.{key} is {lo:g}..{hi:g}")
        out[key] = float(v)
    return out


def _homing(ef: EntityFile, base: EntityFile, read, spec: dict[str, float], *, seed: str) -> None:
    """Attach in-flight enemy-tracking steering to ``ef`` on ``Child State Alive``."""
    raw = read(HOMING_FROM)
    if raw is None:
        raise ProjectileError("Carmilla's bat projectile (homing donor) is not readable")
    donor = EntityFile(raw, "Hero_Carmilla_Bat_Projectile")
    hook = HF.fill_slot(ef, base, "Child State Alive")
    ef.clone([donor.component(p).path for p in HOMING_PARTS],
             group={"": "Homing"}, seed=seed, source=donor)
    ef.set_value("Target Radius", "value", float(spec["range"]))
    ef.set_value("Target Look At", "value_7", math.radians(float(spec["turn"])))
    ef.set_value("Move", "value_2", float(spec["speed"]))
    for p in HOMING_PARTS:
        ef.add_ref(hook, "activates", p)


#: What steering reads other parts through: an Entity Listener's entity (where
#: it stands, the direction to it).
_ENTITY_POS, _ENTITY_DIR = 0x16A2B3E8, 0x16A2B3F0
#: ``follow``: how far from its owner it looks for enemies, how much more being
#: ahead counts than being near, and its speed.
_FOLLOW_RANGE, _FOLLOW_FACING, _FOLLOW_SPEED = 12.0, 5.0, 8.0
#: The ground a path may cross and what each kind costs, as all 41 shipped
#: profiles have it: the flags to include, the flags to leave out, six costs.
_PATH_FILTER = bytes.fromhex("030000003f3f00" "03000000003f00" "06000000") + struct.pack(
    "<6f", *[1.0] * 6)


def _listener(w, name: str, collector: int) -> P.Link:
    return w._add("EntityListenerEntityCpntSettings", name, {
        "listened": w.ids("oCEntityCollectorSelectorSettings", [collector]),
        "template": w.obj("oCResourceWeakRef", bytes(8)), "node": w.node_locator(),
        "while_found": P.Link()}, flags=1)


def _owner(w, name: str) -> P.Link:
    """A listener of the entity that fired the shot."""
    return _listener(w, name, w.sub(
        "oCOwnerEntityCollectorSettings", P.num_bytes(w._bool(True), w.ci) + b"\x00"
        + w.obj("oCResourceWeakRef", bytes(8)) + b"\x00"))


def _move(w, name: str, speed: float) -> P.Link:
    """Fly the way the shot faces, at ``speed`` m/s."""
    zero = P.Num.f32(0)
    return w._add("oCEntityCpntBasicMoveSettings", name, {
        "speed_z": P.Num.f32(float(speed)), "frame": _locator_3d(w), "speed_x": zero,
        "speed_y": zero, "angular_speed_x": zero, "angular_speed_y": zero,
        "angular_speed_z": zero}, flags=1, mode=0)


def _look_at(w, name: str, *, point: P.Num | None = None, direction: P.Num | None = None,
             turn: tuple[float, float, float] | None = None) -> P.Link:
    """Turn the shot to ``point``, or along ``direction``. ``turn``: its speed,
    acceleration and the angle it slows down at, in radians; without one it
    turns in a single frame, and the numbers there are the engine's usual ones."""
    nowhere = P.Num(P.VEC3, bytes(12))
    speed, speeds_up, slows = turn or (math.tau, 200 * math.pi, math.pi / 4)
    return w._add("oCEntityCpntLookAtSettings", name, {
        "turn_entity": True, "start_orientation": _locator_3d(w),
        "target_position": point or nowhere, "use_target_position": w._bool(point is not None),
        "direction": direction or nowhere, "instant": w._bool(turn is None),
        "steering_mode": int(turn is not None), "turn_speed": P.Num.f32(speed, 1),
        "turn_acceleration": P.Num.f32(speeds_up, 1), "slow_down_angle": P.Num.f32(slows, 1),
        "value_11": P.Num.f32(50), "stop_at_target": w._bool(True), "use_angle": False,
        "angle": P.Num.f32(0)}, flags=1, mode=0)


def _follow(ef: EntityFile, base: EntityFile, *, seed: str) -> None:
    """Fly to the nearest enemy ahead, of those near the owner; with none, back
    to the owner."""
    from . import talent_writer as TW
    from . import targeting as T

    for slot in ("Child State Alive", "Basic Dynamic"):
        HF.fill_slot(ef, base, slot)
    ef.set_value("Basic Dynamic", "value_4", 40.0)
    ef.set_value("Basic Dynamic", "value_5", 80.0)
    w = TW.TalentWriter(ef, seed, "Kit Steering")
    nowhere, no = P.Num(P.VEC3, bytes(12)), w._bool(False)

    def name(part: str) -> str:
        return f"Kit Steering {part}"

    owner = _owner(w, name("Owner Entity Listener"))
    at_owner = w._read(owner, _ENTITY_POS, nowhere)
    found = T.enemies(w, name("Follow Traverser"), [T.circle(
        w, P.Num.f32(_FOLLOW_RANGE), at=_locator_3d(w, at_owner))],
        characters=False, flags=TW.PERSISTENT)
    target = T.computer(w, name("Follow Target Computer"), found, P.Num.int(1),
                        score=(P.Num.f32(0), P.Num.f32(10)), repeat=False,
                        origin=_locator_3d(w, at_owner), facing=_FOLLOW_FACING)
    goal = w._selector(name("Follow Target Pos Selector"), [
        w._entry(w._read(target, T.HAS_TARGET, no), w._read(target, T.TARGET_POSITION, nowhere)),
        w._entry(w._bool(True), at_owner)], value_type=P.VEC3, flags=TW.PERSISTENT)
    place = w._read(goal, T.READ_VEC3, nowhere)
    profile = w._add("oCEntityCpntPathfindingProfileSettings", name("Pathfinding Profile"), {
        "agent_radius": P.Num.f32(0.5), "search_extent": 25.0, "filter": _PATH_FILTER},
        flags=0x101)
    zero = P.Num.f32(0)
    path = w._add("oCEntityCpntAttackPosComputerSettings", name("Attack Pos Computer"), {
        "path_update_period": zero, "target_position": place, "target_radius": zero,
        "stop_in_range": no, "min_distance": P.Num.f32(0.5), "best_distance": P.Num.f32(1),
        "max_distance": P.Num.f32(2), "pathfinding": profile}, flags=TW.PERSISTENT)
    look = _look_at(w, name("Look At TopDown"), point=place,
                    turn=(math.radians(300), math.pi, math.pi / 2))
    move = _move(w, name("Basic Move"), _FOLLOW_SPEED)
    w.state(name("Active"), flags=TW.PERSISTENT, while_active=(
        owner, found, target, goal, profile, path, look, move))
    ef.add_ref("Child State Alive", "while_active", name("Active"))


_RETURN_FROM = "Heroes\\Hero_Melusine\\Hero_Melusine_Wisp.entity.ot"
_RETURN_PARTS = ("Owner Position Listener", "Recall Pathfinding Profile",
                 "Recall Steering", "Look At")


def _return(ef: EntityFile, base: EntityFile, read, return_after: float, *, seed: str) -> None:
    """Curve back to the owner from ``return_after`` seconds on."""
    from . import talent_writer as TW

    raw = read(_RETURN_FROM)
    if raw is None:
        raise ProjectileError(f"steering donor is missing: {_RETURN_FROM}")
    donor = EntityFile(raw, "Hero_Melusine_Wisp")
    names = {part: f"Kit Steering {part}" for part in _RETURN_PARTS}
    ef.clone([donor.component(p).path for p in _RETURN_PARTS], rename=names, seed=seed,
             source=donor)
    HF.fill_slot(ef, base, "Child State Alive")
    HF.fill_slot(ef, base, "Basic Dynamic")
    w = TW.TalentWriter(ef, seed, "Kit Steering")
    state = "Kit Steering Active"
    w.state(state, flags=TW.PERSISTENT)
    ef.set_value("Basic Dynamic", "value_4", 40.0)
    ef.set_value("Basic Dynamic", "value_5", 120.0)
    out_move = "Kit Steering Move"
    ef.clone([donor.component("Move").path], rename={"Move": out_move},
             seed=seed + ":move", source=donor)
    ef.set_value(out_move, "value_2", 15.0)
    ef.add_ref("Child State Alive", "while_active", out_move)
    ef.add_ref("Child State Alive", "while_active", names["Owner Position Listener"])
    for key in ("Recall Pathfinding Profile", "Recall Steering", "Look At"):
        ef.add_ref(state, "while_active", names[key])
    ef.set_ref(names["Look At"], "value_5", names["Recall Steering"])
    ef.set_value(names["Look At"], "value_8", 12.0)
    ef.set_value(names["Recall Pathfinding Profile"], "value_2", 0.5)
    ef.set_value(names["Recall Steering"], "value_4", 15.0)
    timer = "Kit Return Timer"
    lifetime = base.component("Lifetime Timer")
    ef.clone([lifetime.path], rename={lifetime.name: timer}, seed=seed + ":return", source=base)
    ef.set_value(timer, "duration", return_after)
    ef.set_value(timer, "count", 1)
    ef.set_ref(timer, "on_tick", None)
    ef.set_ref(timer, "on_end", state)
    ef.set_ref(timer, "state", None)
    ef.add_ref("Child State Alive", "while_active", timer)
    ef.add_ref("Child State Alive", "on_exit_deactivate", state)


#: Boomerang snap-return and catch-on-arrival (Row 33 #674): the shot turns at
#: once towards its owner and despawns within ``catch`` metres of them.
BOOMERANG_DEFAULTS = {"speed": 15.0, "catch": 1.0}
BOOMERANG_RANGES = {"after": (0.05, 60.0), "speed": (1.0, 100.0), "catch": (0.2, 5.0)}
#: The distance between two points, as a value operation, and its result.
_DISTANCE, _READ_OP = 0x17B29EAD, 0x17AE7811
#: A Float Test's "at most".
_AT_MOST = 5


def parse_boomerang(raw, what: str = "boomerang") -> dict[str, float] | None:
    """Parse ``boomerang = <seconds> | { after, speed, catch }``."""
    if raw is None or raw is False:
        return None
    if not isinstance(raw, bool) and isinstance(raw, (int, float)):
        raw = {"after": raw}
    if not isinstance(raw, dict) or set(raw) - set(BOOMERANG_RANGES) or "after" not in raw:
        keys = ", ".join(BOOMERANG_RANGES)
        raise ProjectileError(f"{what}: seconds or {{ {keys} }} (after required)")
    out = dict(BOOMERANG_DEFAULTS)
    for key, (lo, hi) in BOOMERANG_RANGES.items():
        if key not in raw:
            continue
        v = raw[key]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise ProjectileError(f"{what}.{key} is {lo:g}..{hi:g}")
        out[key] = float(v)
    return out


def _boomerang(ef: EntityFile, base: EntityFile, spec: dict[str, float], *, seed: str) -> None:
    """Snap-return to owner after ``spec['after']`` s and despawn on catch."""
    from . import talent_writer as TW

    for slot in ("Child State Alive", "Basic Dynamic", "Event Despawn"):
        HF.fill_slot(ef, base, slot)
    ef.set_value("Basic Dynamic", "value_4", 40.0)
    ef.set_value("Basic Dynamic", "value_5", 80.0)

    w = TW.TalentWriter(ef, seed, "Kit Return")
    zero, nowhere = P.Num.f32(0), P.Num(P.VEC3, bytes(12))

    def part(cls: str, name: str, values: dict, **kw) -> P.Link:
        return w._add(cls, f"Kit Return {name}", values, **{"flags": TW.PERSISTENT, **kw})

    me = _listener(w, "Kit Return Self Listener", w.sub(
        "oCSelfEntityCollectorSettings", P.num_bytes(w._bool(True), w.ci)))
    owner = _owner(w, "Kit Return Owner Listener")
    _move(w, "Kit Return Move", spec["speed"])
    look = _look_at(w, "Kit Return Default Look At",
                    direction=w._read(owner, _ENTITY_DIR, nowhere))

    catch = part("oCEntityCpntValueSettings", "Retrieve Distance", {
        "value": P.Num.f32(float(spec["catch"])), "flag": 0}, flags=0x101)
    points = b"".join(struct.pack("<Ii", 0, -1) + P.num_bytes(
        w._read(x, _ENTITY_POS, nowhere), w.ci) for x in (me, owner))
    distance = part("oCEntityCpntValueOperationsSettings", "Distance To Owner Operation", {
        "operations": w.obj("oCEntityCpntNodeSettings",
                            struct.pack("<II", _DISTANCE, 2) + points)})
    near = w.sub("oCEntityCpntFloatTestSettings", P.num_bytes(
        w._read(distance, _READ_OP, zero), w.ci) + P.num_bytes(
        w._read(catch, TW.READ_VALUE, zero), w.ci) + struct.pack("<I", _AT_MOST))
    caught = part("oCEntityCpntTesterSettings", "Axe Retrieved Tester", {
        "on_true": TW.link_to(ef, "Event Despawn"), "deactivate_on_false": P.Link(),
        "on_false": P.Link(), "deactivate_on_true": P.Link(),
        "test": w.obj("oCCombinerCpntTestSettings", b"\x00\x00" + struct.pack("<II", 1, near)),
        "while_true": P.Link(), "while_false": P.Link()})

    state = "Kit Return State"
    w.state(state, flags=TW.PERSISTENT, while_active=(look, distance, caught))

    timer = "Kit Return Timer"
    lifetime = base.component("Lifetime Timer")
    ef.clone([lifetime.path], rename={lifetime.name: timer}, group={lifetime.group: "Kit Return"},
             seed=seed + ":timer", source=base)
    ef.set_value(timer, "duration", float(spec["after"]))
    ef.set_value(timer, "count", 1)
    ef.set_ref(timer, "on_tick", None)
    ef.set_ref(timer, "on_end", state)
    ef.set_ref(timer, "state", None)

    for name in ("Kit Return Move", "Kit Return Owner Listener", "Kit Return Self Listener",
                 timer):
        ef.add_ref("Child State Alive", "while_active", name)
    ef.add_ref("Child State Alive", "on_exit_deactivate", state)


__all__ = ["BASE", "BASE_IMPACT", "BOOMERANG_DEFAULTS", "BOOMERANG_RANGES", "FIELDS",
           "HOMING_DEFAULTS", "HOMING_RANGES", "MODEL", "PITCH", "SIZE", "WIDTH_RANGE",
           "ProjectileError", "build", "parse_boomerang", "parse_homing", "parse_width"]
