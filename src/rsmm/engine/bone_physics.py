"""Bone physics in an entity: the Bullet bodies and springs on a skeleton's bones.

Ported, with the author's permission, from segamanov's RW Mod Studio add-on
(``core/physics.py``), which read the layout from all 97 PHYSIC parts of the
corpus and the exe's Serialize/Bullet set-up. None of it is proven in game yet.

**Part** ``Physic Anims\\<Hero> PHYSIC`` (also ``_Ragdoll``, Beowulf's
``_Shield``, Red's ``HUMAIN`` / ``CLOAK`` / ``WOLF FUR``) is an
``oCEntityCpntPhysicSkeletonAnimSettings``. Its ``bytes_4`` field is 109 bytes
of header, ``u32 n`` + n VOLUME object numbers, ``u32 m`` + m CONSTRAINT object
numbers, and 328 bytes of tail. Header u32 @93 / @101 read as a Bullet
collision group / mask; the tail starts with a gravity factor and ends with a
body scale.

**Volume** ``oCBonePhysicVolumeSettings`` = a body on a bone: u8 kinematic (1 =
an anchor that follows the animation), lstr bone, u32 2 (shape descriptor
version), u32 shape (0 box: 3 outer half sizes; 1 sphere: radius; 2 cylinder:
radius + half height; 4 capsule: radius + distance between the hemisphere
centres; Y = the bone axis), a 4x4 body matrix in bone axes (3 rotation rows
with a 0 fourth column, then centre + 1.0), mass, friction, damping, then an
"enabled" value picker.

**Constraint** ``oCBonePhysicConstraintSettings`` = a
btGeneric6DofSpring2Constraint between ``"Volume <A>"`` and ``"Volume <B>"``
(A the parent): 6 f32 translation limits, 6 f32 rotation limits in radians
(lower xyz, upper xyz; Y is the twist around the bone, lower > upper = free),
spring stiffness, spring damping.

**Masks**: a layer node's ``bytes_7`` lists bones by name with a weight. The
``Physic Layer`` that applies a PHYSIC part blends a bone's physics pose by its
weight (1 = simulated, 0 = animation), so a new simulated bone also needs
weight 1 there.

A new body clones the nearest simulated volume of the part and its constraint;
when the parent bone has no body, a kinematic anchor (a clone of the part's
anchor) is added for it first. New objects go right after the part's own, and
every pointer after them shifts by one; removal is the reverse.
"""

from __future__ import annotations

import math
import re
import struct
from dataclasses import dataclass, field, replace

from .cooked import MARK_BEGIN

PHYSIC_CLS = "oCEntityCpntPhysicSkeletonAnimSettings"
VOLUME_CLS = "oCBonePhysicVolumeSettings"
CONSTRAINT_CLS = "oCBonePhysicConstraintSettings"
LAYER_CLS = "oCEntityCpntAnimLayerNodeSettings"
HEAD_LEN, TAIL_LEN = 109, 328
SHAPES = {0: ("box", 3), 1: ("sphere", 1), 2: ("cylinder", 2), 3: ("cone", 2), 4: ("capsule", 2)}
SHAPE_OF = {"box": 0, "sphere": 1, "cylinder": 2, "capsule": 4}
VOL_PREFIX = "Volume "
IDENT_ROT = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0)


class PhysicsError(ValueError):
    """The entity's physics is not in a shape this module edits; nothing changed."""


@dataclass
class Volume:
    bone: str
    kinematic: bool
    shape: int
    size: tuple
    rot: tuple
    offset: tuple
    p0: float = 1.0
    mass: float = 1.0
    friction: float = 0.5
    damping: float = 0.5
    kind: int = 2
    picker: bytes = b""
    cls: bytes = b""
    obj: int = -1


@dataclass
class Constraint:
    a: str
    b: str
    lin_lo: tuple
    lin_hi: tuple
    ang_lo: tuple
    ang_hi: tuple
    stiffness: float
    spring_damping: float
    cls: bytes = b""
    obj: int = -1


def _lstr(b: bytes, at: int) -> tuple[str, int]:
    n = struct.unpack_from("<I", b, at)[0]
    return b[at + 4:at + 4 + n].decode("latin-1"), at + 4 + n


def _lstr_bytes(s: str) -> bytes:
    b = s.encode("latin-1")
    return struct.pack("<I", len(b)) + b


def parse_volume(p: bytes, obj: int = -1) -> Volume:
    kin = p[4]
    bone, at = _lstr(p, 5)
    kind, shape = struct.unpack_from("<II", p, at)
    at += 8
    if shape not in SHAPES or kin not in (0, 1):
        raise PhysicsError(f"volume #{obj}: unknown layout (shape {shape}, flag {kin})")
    k = SHAPES[shape][1]
    fl = struct.unpack_from(f"<{k + 19}f", p, at)
    at += 4 * (k + 19)
    if p[at:at + 4] != MARK_BEGIN:
        raise PhysicsError(f"volume #{obj} ({bone}): no value picker after its numbers")
    return Volume(bone, bool(kin), shape, fl[:k], fl[k:k + 12], fl[k + 12:k + 15],
                  *fl[k + 15:k + 19], kind=kind, picker=bytes(p[at:]), cls=bytes(p[:4]), obj=obj)


def encode_volume(v: Volume) -> bytes:
    k = SHAPES[v.shape][1]
    if len(v.size) != k or len(v.rot) != 12 or len(v.offset) != 3:
        raise PhysicsError(f"volume {v.bone}: a {SHAPES[v.shape][0]} needs {k} size number(s)")
    return (v.cls + bytes([1 if v.kinematic else 0]) + _lstr_bytes(v.bone)
            + struct.pack("<II", v.kind, v.shape)
            + struct.pack(f"<{k + 19}f", *v.size, *v.rot, *v.offset, v.p0, v.mass, v.friction,
                          v.damping) + v.picker)


def parse_constraint(p: bytes, obj: int = -1) -> Constraint:
    a, at = _lstr(p, 4)
    b, at = _lstr(p, at)
    if len(p) - at != 56 or not a.startswith(VOL_PREFIX) or not b.startswith(VOL_PREFIX):
        raise PhysicsError(f"constraint #{obj}: unknown layout")
    f = struct.unpack_from("<14f", p, at)
    return Constraint(a[len(VOL_PREFIX):], b[len(VOL_PREFIX):], f[0:3], f[3:6], f[6:9], f[9:12],
                      f[12], f[13], cls=bytes(p[:4]), obj=obj)


def encode_constraint(c: Constraint) -> bytes:
    return (c.cls + _lstr_bytes(VOL_PREFIX + c.a) + _lstr_bytes(VOL_PREFIX + c.b)
            + struct.pack("<14f", *c.lin_lo, *c.lin_hi, *c.ang_lo, *c.ang_hi, c.stiffness,
                          c.spring_damping))


def parse_lists(b: bytes) -> tuple[bytes, list[int], list[int], bytes]:
    """bytes_4 -> (header, volume numbers, constraint numbers, tail)."""
    try:
        nv = struct.unpack_from("<I", b, HEAD_LEN)[0]
        vids = list(struct.unpack_from(f"<{nv}I", b, HEAD_LEN + 4))
        at = HEAD_LEN + 4 + 4 * nv
        nc = struct.unpack_from("<I", b, at)[0]
        cids = list(struct.unpack_from(f"<{nc}I", b, at + 4))
        at += 4 + 4 * nc
    except struct.error as e:
        raise PhysicsError(f"physics settings: unexpected layout ({e})") from e
    if len(b) - at != TAIL_LEN:
        raise PhysicsError(f"physics settings: {len(b) - at} bytes after the lists, "
                           f"expected {TAIL_LEN}")
    return bytes(b[:HEAD_LEN]), vids, cids, bytes(b[at:])


def encode_lists(head: bytes, vids: list[int], cids: list[int], tail: bytes) -> bytes:
    return (head + struct.pack(f"<I{len(vids)}I", len(vids), *vids)
            + struct.pack(f"<I{len(cids)}I", len(cids), *cids) + tail)


@dataclass
class Physic:
    path: str
    head: bytes
    vol_ids: list[int]
    con_ids: list[int]
    tail: bytes
    volumes: list[Volume] = field(default_factory=list)
    constraints: list[Constraint] = field(default_factory=list)

    @property
    def ragdoll(self) -> bool:
        return "ragdoll" in self.path.lower()

    def volume(self, bone: str) -> Volume | None:
        return next((v for v in self.volumes if v.bone == bone), None)


def _bytes4(ef, path: str) -> tuple[bytes, int, int]:
    c, f, at = ef._field(path, "bytes_4")
    lo = at + f.offset
    return bytes(ef.objects[c.index - 1][lo:lo + f.size]), lo, lo + f.size


def physics(ef) -> list[Physic]:
    """The PHYSIC parts of an EntityFile, with their volumes and constraints."""
    out = []
    for c in ef.graph().components:
        if c.cls != PHYSIC_CLS:
            continue
        head, vids, cids, tail = parse_lists(_bytes4(ef, c.path)[0])
        ph = Physic(c.path, head, vids, cids, tail)
        for x in vids:
            if ef._class(x) != VOLUME_CLS:
                raise PhysicsError(f"{c.path}: object #{x} in its volume list is a {ef._class(x)}")
            ph.volumes.append(parse_volume(bytes(ef.objects[x]), x))
        for x in cids:
            if ef._class(x) != CONSTRAINT_CLS:
                raise PhysicsError(f"{c.path}: object #{x} in its constraint list is a "
                                   f"{ef._class(x)}")
            ph.constraints.append(parse_constraint(bytes(ef.objects[x]), x))
        out.append(ph)
    return out


def _part(ef, path: str) -> Physic:
    return next(x for x in physics(ef) if x.path == path)


def _write_lists(ef, ph: Physic, vids: list[int], cids: list[int]) -> None:
    _b, lo, hi = _bytes4(ef, ph.path)
    ef.objects[ef.component(ph.path).index - 1][lo:hi] = encode_lists(ph.head, vids, cids, ph.tail)


# --- inserting / deleting an object and shifting every pointer past it ---------------

def _reset(ef) -> None:
    ef._parts = {}


def _renumber_vector(ef, fix) -> None:
    from .entity_append import component_vector
    off, ids = component_vector(bytes(ef.trailer))
    new = [fix(i) for i in ids]
    if new != ids:
        struct.pack_into(f"<{len(new)}I", ef.trailer, off + 4, *new)


class _HeadersHidden:
    """Mask the header and tail of every PHYSIC ``bytes_4`` while pointers are
    looked for. Their numbers are not pointers, but a collision group of 16 or
    a mask of 8 reads as one: in a skin entity, where the PHYSIC copy and its
    volumes sit at the start of the file, they were "shifted" with the objects
    and the character flew off in game (RW Mod Studio, 2026-11-30). The list
    counts stay visible: they are how the vectors are found."""

    def __init__(self, ef):
        self.ef = ef
        self.saved: list = []

    def __enter__(self):
        for c in self.ef.graph().components:
            if c.cls != PHYSIC_CLS:
                continue
            b, lo, hi = _bytes4(self.ef, c.path)
            head, vids, cids, tail = parse_lists(b)
            self.saved.append((c.path, head, tail))
            self.ef.objects[c.index - 1][lo:hi] = encode_lists(
                b"\xff" * len(head), vids, cids, b"\xff" * len(tail))
        _reset(self.ef)
        return self

    def __exit__(self, *_exc):
        for path, head, tail in self.saved:
            b, lo, hi = _bytes4(self.ef, path)
            _h, vids, cids, _t = parse_lists(b)
            self.ef.objects[self.ef.component(path).index - 1][lo:hi] = encode_lists(
                head, vids, cids, tail)
        _reset(self.ef)


def _pointers(ef):
    """Pointers, minus candidates in the trailer: the u32 16 every entity
    keeps right behind its component vector read as a pointer to object 16
    (the vector itself is renumbered by _renumber_vector)."""
    owned, ambiguous = ef.pointers()
    n = len(ef.objects)
    owned = {x: p for x, p in owned.items() if p.owner < n}
    ambiguous = {x: [p for p in c if p.owner < n] for x, c in ambiguous.items()}
    for x, c in list(ambiguous.items()):
        if len(c) == 1:
            owned[x] = c[0]
            del ambiguous[x]
        elif not c:
            del ambiguous[x]
    return owned, ambiguous


def _insert_object(ef, at: int, payload: bytes) -> None:
    with _HeadersHidden(ef):
        owned, ambiguous = _pointers(ef)
        if any(x >= at for x in ambiguous):
            raise PhysicsError(f"object #{at}: objects after it have unclear owners; not inserted")
        for x, p in owned.items():
            if x >= at:
                struct.pack_into("<I", ef._payload(p.owner), p.offset, x + 1)
        _renumber_vector(ef, lambda i: i + 1 if i >= at else i)
        if at < ef._first_new:
            ef._first_new += 1
        ef.objects.insert(at, bytearray(payload))
        _reset(ef)


def _delete_object(ef, x: int) -> None:
    with _HeadersHidden(ef):
        owned, ambiguous = _pointers(ef)
        if any(y > x for y in ambiguous):
            raise PhysicsError(f"object #{x}: objects after it have unclear owners; not removed")
        if x in owned or x in ef.component_ids:
            raise PhysicsError(f"object #{x} is still referenced; not removed")
        if any(p.owner == x for p in owned.values()):
            raise PhysicsError(f"object #{x} owns other objects; not removed")
        for y, p in owned.items():
            if y > x:
                struct.pack_into("<I", ef._payload(p.owner), p.offset, y - 1)
        _renumber_vector(ef, lambda i: i - 1 if i > x else i)
        if x < ef._first_new:
            ef._first_new -= 1
        del ef.objects[x]
        _reset(ef)


# --- presets ------------------------------------------------------------------------

#: Medians of the shipped bodies by what the bone is (RW Mod Studio's survey of
#: the 13 heroes, companions and skins). ``falloff`` scales stiffness and mass
#: per link from the chain root (Wyrm's tail: stiffness 10 -> 8 -> 2 -> 0.5).
#: Degrees for swing (X/Z) and twist (Y, along the bone); metres for sizes.
PRESETS: dict[str, dict] = {
    "hair": {"radius": 0.05, "depth": 0.03, "length": 0.15, "mass": 1.0, "damping": 0.5,
             "swing": 30.0, "twist": 10.0, "stiffness": 3.0, "spring_damping": 0.2,
             "falloff": 0.7},
    "cloth": {"radius": 0.10, "depth": 0.03, "length": 0.2, "mass": 1.0, "damping": 0.5,
              "swing": 30.0, "twist": 15.0, "stiffness": 3.0, "spring_damping": 0.5,
              "falloff": 0.85},
    "tail": {"radius": 0.08, "depth": 0.08, "length": 0.2, "mass": 0.4, "damping": 0.8,
             "swing": 40.0, "twist": 10.0, "stiffness": 10.0, "spring_damping": 0.15,
             "falloff": 0.6},
    "ornament": {"radius": 0.03, "depth": 0.03, "length": 0.1, "mass": 0.3, "damping": 0.3,
                 "swing": 30.0, "twist": 5.0, "stiffness": 3.0, "spring_damping": 0.1,
                 "falloff": 0.5},
    "stiff": {"radius": 0.05, "depth": 0.04, "length": 0.15, "mass": 1.0, "damping": 0.7,
              "swing": 10.0, "twist": 3.0, "stiffness": 10.0, "spring_damping": 0.3,
              "falloff": 1.0},
}
_CATEGORIES = (("hair", r"hair|braid|ponytail|bang|lock|pigtail|beard|mane|fur"),
               ("tail", r"tail"),
               ("cloth", r"dress|skirt|cape|cloak|scarf|mantle|robe|cloth|coat|sleeve|belt|veil"
                         r"|apron|sash|ribbon|flap|banner|tunic"),
               ("ornament", r"feather|earring|handle|chain|pendant|tassel|bag|pouch|jewel|horn"
                            r"|hat|plume|bell|charm|lantern|book|bottle|key"))
#: The numbers a step may set over its preset.
PARAMS = frozenset({"shape", "radius", "length", "depth", "mass", "damping", "friction",
                    "swing", "twist", "stiffness", "spring_damping", "link"})


def guess_preset(bone: str) -> str:
    low = bone.lower()
    return next((c for c, rx in _CATEGORIES if re.search(rx, low)), "hair")


def params(preset: str | None, bone: str, values: dict | None = None) -> dict:
    """Volume and constraint fields from a preset (default: by the bone's
    name) with ``values`` over it. ``link`` is the link number from the chain
    root (stiffness and mass x falloff^link)."""
    preset = preset or guess_preset(bone)
    if preset not in PRESETS:
        raise PhysicsError(f"no preset {preset!r}; have {', '.join(PRESETS)}")
    v = dict(values or {})
    bad = set(v) - PARAMS
    if bad:
        raise PhysicsError(f"unknown physics value(s) {', '.join(sorted(bad))}; "
                           f"have {', '.join(sorted(PARAMS))}")
    base = PRESETS[preset]
    pr = {**base, **{k: x for k, x in v.items() if k != "shape"}}
    shape = SHAPE_OF.get(str(v.get("shape", "box")))
    if shape is None:
        raise PhysicsError(f"shape must be one of {', '.join(SHAPE_OF)}")
    fall = base["falloff"] ** max(0, int(v.get("link", 0)))
    length, r = max(float(pr["length"]), 0.01), max(float(pr["radius"]), 0.001)
    if shape == 1:
        size: tuple = (r,)
    elif shape == 4:
        size = (r, max(length - 2.0 * r, 0.0))
    elif shape == 2:
        size = (r, length / 2.0)
    else:
        # The preset's cross thickness keeps its proportion to the radius.
        depth = float(v["depth"]) if "depth" in v else base["depth"] * r / base["radius"]
        size = (r, length / 2.0, depth)
    sw, tw = math.radians(float(pr["swing"])), math.radians(float(pr["twist"]))
    return {"volume": {"shape": shape, "size": size, "offset": (0.0, length / 2.0, 0.0),
                       "rot": IDENT_ROT, "mass": float(pr["mass"]) * fall,
                       "damping": float(pr["damping"]),
                       "friction": float(v.get("friction", 0.5)), "kinematic": False},
            "constraint": {"lin_lo": (0.0, 0.0, 0.0), "lin_hi": (0.0, 0.0, 0.0),
                           "ang_lo": (-sw, -tw, -sw), "ang_hi": (sw, tw, sw),
                           "stiffness": float(pr["stiffness"]) * fall,
                           "spring_damping": float(pr["spring_damping"])}}


def _apply_volume(v: Volume, p: dict | None) -> Volume:
    if not p:
        return v
    kw = {k: p[k] for k in ("shape", "size", "offset", "rot", "mass", "friction", "damping")
          if k in p}
    if "kinematic" in p:
        kw["kinematic"] = bool(p["kinematic"])
    for k in ("size", "offset", "rot"):
        if k in kw:
            kw[k] = tuple(float(x) for x in kw[k])
    return replace(v, **kw)


def _apply_constraint(c: Constraint, p: dict | None) -> Constraint:
    if not p:
        return c
    kw = {k: p[k] for k in ("lin_lo", "lin_hi", "ang_lo", "ang_hi", "stiffness",
                            "spring_damping") if k in p}
    for k in ("lin_lo", "lin_hi", "ang_lo", "ang_hi"):
        if k in kw:
            kw[k] = tuple(float(x) for x in kw[k])
    return replace(c, **kw)


# --- edits ---------------------------------------------------------------------------

def _pick(phs: list[Physic], bone: str) -> Physic:
    main = [p for p in phs if not p.ragdoll]
    if not main:
        raise PhysicsError("this entity has no physics part (PHYSIC)")
    return next((p for p in main if p.volume(bone)), None) or max(
        main, key=lambda p: sum(not v.kinematic for v in p.volumes))


def _donor(ph: Physic, parent_bone: str) -> tuple[Volume, Constraint]:
    """A simulated volume with its parent constraint, preferring one hung from
    the same parent."""
    link = {c.b: c for c in ph.constraints}
    cand = [(v, link[v.bone]) for v in ph.volumes if not v.kinematic and v.bone in link]
    if not cand:
        raise PhysicsError(f"{ph.path}: no simulated bone to copy from")
    return min(cand, key=lambda vc: vc[1].a != parent_bone)


def add_bone(ef, bone: str, parent_bone: str, p: dict | None = None) -> str:
    """A simulated body on ``bone``, sprung to ``parent_bone`` (in place); the
    parent gets a kinematic anchor when it has no body. -> the part's path."""
    ph = _pick(physics(ef), parent_bone)
    if ph.volume(bone):
        raise PhysicsError(f"{bone} already has a body in {ph.path}")
    dv, dc = _donor(ph, parent_bone)
    p = p or {}
    if ph.volume(parent_bone) is None:
        kin = [v for v in ph.volumes if v.kinematic]
        base = min(kin, key=lambda v: v.shape != 1) if kin else dv
        at = max(ph.vol_ids) + 1
        _insert_object(ef, at, encode_volume(replace(base, bone=parent_bone, kinematic=True,
                                                     damping=0.0)))
        ph = _part(ef, ph.path)
        _write_lists(ef, ph, [*ph.vol_ids, at], ph.con_ids)
        ph = _part(ef, ph.path)
    at = max(ph.vol_ids) + 1
    _insert_object(ef, at, encode_volume(_apply_volume(replace(dv, bone=bone), p.get("volume"))))
    ph = _part(ef, ph.path)
    _write_lists(ef, ph, [*ph.vol_ids, at], ph.con_ids)
    ph = _part(ef, ph.path)
    at = max(ph.con_ids) + 1
    _insert_object(ef, at, encode_constraint(
        _apply_constraint(replace(dc, a=parent_bone, b=bone), p.get("constraint"))))
    ph = _part(ef, ph.path)
    _write_lists(ef, ph, ph.vol_ids, [*ph.con_ids, at])
    set_mask_weight(ef, bone, ph.path, 1.0)
    return ph.path


def set_bone(ef, bone: str, p: dict) -> str:
    """New numbers for the body ``bone`` already has (in place)."""
    for ph in physics(ef):
        v = ph.volume(bone)
        if v is None or ph.ragdoll:
            continue
        ef.objects[v.obj][:] = encode_volume(_apply_volume(v, p.get("volume")))
        c = next((k for k in ph.constraints if k.b == bone), None)
        if c is not None and p.get("constraint"):
            ef.objects[c.obj][:] = encode_constraint(_apply_constraint(c, p["constraint"]))
        _reset(ef)
        return ph.path
    raise PhysicsError(f"{bone} has no body")


def remove_bone(ef, bone: str) -> list[str]:
    """``bone``'s body and its spring gone from every non-ragdoll PHYSIC part;
    bones sprung to it are sprung to its parent instead. An anchor with bones
    sprung to it is refused: remove those first. -> the parts changed."""
    done = []
    for path in [p.path for p in physics(ef) if not p.ragdoll]:
        ph = _part(ef, path)
        if ph.volume(bone) is None:
            continue
        up = next((c.a for c in ph.constraints if c.b == bone), None)
        kids = [c for c in ph.constraints if c.a == bone]
        if kids and up is None:
            raise PhysicsError(f"{bone} anchors {', '.join(c.b for c in kids)} in {path}; "
                               "remove those first")
        gone_v = [v.obj for v in ph.volumes if v.bone == bone]
        gone_c = [c.obj for c in ph.constraints if c.b == bone]
        for c in kids:
            ef.objects[c.obj][:] = encode_constraint(replace(c, a=up))
        _write_lists(ef, ph, [x for x in ph.vol_ids if x not in gone_v],
                     [x for x in ph.con_ids if x not in gone_c])
        _reset(ef)
        for x in sorted(gone_v + gone_c, reverse=True):
            _delete_object(ef, x)
        set_mask_weight(ef, bone, path, 0.0)
        done.append(path)
    if not done:
        raise PhysicsError(f"{bone} has no body")
    return done


# --- layer masks ---------------------------------------------------------------------

def _mask_split(b: bytes) -> tuple[int, str, list[float], list[str], bytes]:
    if not b or len(b) < 9:
        raise PhysicsError("not a bone mask")
    flag = b[0]
    split, at = _lstr(b, 1)
    n = struct.unpack_from("<I", b, at)[0]
    at += 4
    w = list(struct.unpack_from(f"<{n}f", b, at))
    at += 4 * n
    if struct.unpack_from("<I", b, at)[0] != n:
        raise PhysicsError("bone mask: weight and name counts differ")
    at += 4
    names = []
    for _ in range(n):
        s, at = _lstr(b, at)
        names.append(s)
    return flag, split, w, names, bytes(b[at:])


def _mask_join(flag: int, split: str, w: list[float], names: list[str], tail: bytes) -> bytes:
    return (bytes([flag]) + _lstr_bytes(split) + struct.pack(f"<I{len(w)}f", len(w), *w)
            + struct.pack("<I", len(names)) + b"".join(_lstr_bytes(n) for n in names) + tail)


def _physics_layers(ef, physic: str) -> list[str]:
    """Layer parts whose ``ref_6`` applies the PHYSIC part ``physic``."""
    from . import entity_fields as EF
    leaf = physic.rsplit("\\", 1)[-1]
    out = []
    for c in ef.graph().components:
        if c.cls != LAYER_CLS:
            continue
        r6 = next((f for f in EF.fields(c) if f.name == "ref_6"), None)
        if r6 and "[Bullet physic skeleton anim]" in r6.text \
                and r6.text.split("]", 1)[1].strip().rsplit("\\", 1)[-1].strip() == leaf:
            out.append(c.path)
    return out


def set_mask_weight(ef, bone: str, physic: str, weight: float) -> list[str]:
    """``bone``'s weight in the masks of the layers that apply ``physic``
    (a row is added when missing and the weight is not 0)."""
    done = []
    for part in _physics_layers(ef, physic):
        c, f, at = ef._field(part, "bytes_7")
        lo = at + f.offset
        b = bytes(ef.objects[c.index - 1][lo:lo + f.size])
        flag, split, w, names, tail = _mask_split(b)
        if bone in names:
            w[names.index(bone)] = float(weight)
        elif weight:
            names.append(bone)
            w.append(float(weight))
        else:
            continue
        nb = _mask_join(flag, split, w, names, tail)
        if nb != b:
            ef.objects[c.index - 1][lo:lo + f.size] = nb
            _reset(ef)
        done.append(part)
    return done
