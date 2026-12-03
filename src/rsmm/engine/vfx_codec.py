"""The VFX format (``*.vfx.ot.ScheduledVfxSettings.gen``): decode a shipped
effect into plain values and write one from values, byte for byte.

A cooked effect is an object graph (``cooked``): section 0 lists each
object's class, one section per object, and the root (``oCScheduledVfxSettings``)
last. Each object's bytes are what its class's ``Serialize`` writes, parents
first, through the serializer's stream calls (vtable offsets on the stream):

* ``+0x70`` one byte, ``+0x78`` a float, ``+0x90``/``+0x98`` a u32,
  ``+0x60`` a string (u32 length + bytes), ``+0xa0`` an INLINE object
  (``MARK_BEGIN``, u32 class index, its body, ``MARK_END``), and the
  pointer-vector helper (``FUN_140207bd0``) a u32 count + that many object ids.

Each class below is ONE function used both ways (``_Io`` reads into a dict or
writes from it), transcribed from its ``Serialize`` with every version gate
resolved against the class table's version (the serializer's
``GetClassVersion``), so the reader and the writer cannot drift apart.
Addresses are the b9c3642884a8 build's ``Serialize`` (vtable slot 3).
``tests/test_vfx_codec.py`` re-encodes every shipped effect byte for byte.

Field names: where the engine registers a member for its editor (a class's
field registrar names each ``m_…`` member and its object offset, e.g.
``m_fAverageTime`` at +0x10 of the random-force effector), the field here is
that name in snake case without the type prefix (``average_time``). The engine
names about a third of the members; the rest are named here for what they do
when that is known, otherwise for their object offset (``value_2c``).

A class without a function here is kept as its raw bytes (an object section)
or, inline, as the raw bytes between its markers: a shipped effect always
round-trips; only the classes listed can be WRITTEN from values.
"""

from __future__ import annotations

import struct
from collections.abc import Callable
from dataclasses import dataclass, field

from . import cooked

_B, _E = cooked.MARK_BEGIN, cooked.MARK_END


class VfxError(ValueError):
    pass


@dataclass
class Obj:
    """One object: its class and its fields (``raw`` for a class the codec
    does not know). Inline objects nest as ``Obj`` values in ``fields``."""
    cls: str
    fields: dict = field(default_factory=dict)
    raw: bytes | None = None


class _Io:
    """A read or a write over one object body, driven by a class function."""

    def __init__(self, names: list[str], versions: dict[str, int], data: bytes | None = None):
        self.names, self.versions = names, versions
        self.reading = data is not None
        self.b = data or b""
        self.o = 0
        self.out = bytearray()
        self.d: dict = {}

    # -- versions --
    def ver(self, cls: str) -> int:
        return self.versions[cls]

    # -- primitives --
    def _prim(self, name: str, fmt: str):
        n = struct.calcsize(fmt)
        if self.reading:
            if self.o + n > len(self.b):
                raise VfxError(f"{name}: past the end")
            (v,) = struct.unpack_from(fmt, self.b, self.o)
            self.o += n
            self.d[name] = v
        else:
            self.out += struct.pack(fmt, self.d[name])
        return self.d[name]

    def u8(self, name: str):
        return self._prim(name, "<B")

    def u32(self, name: str):
        return self._prim(name, "<I")

    def u64(self, name: str):
        """Stream ``+0x80``: eight bytes."""
        return self._prim(name, "<Q")

    def f32(self, name: str):
        return self._prim(name, "<f")

    def floats(self, name: str, n: int):
        if self.reading:
            if self.o + 4 * n > len(self.b):
                raise VfxError(f"{name}: past the end")
            self.d[name] = list(struct.unpack_from(f"<{n}f", self.b, self.o))
            self.o += 4 * n
        else:
            v = self.d[name]
            if len(v) != n:
                raise VfxError(f"{name}: {n} numbers, got {len(v)}")
            self.out += struct.pack(f"<{n}f", *v)
        return self.d[name]

    def str(self, name: str):
        if self.reading:
            (n,) = struct.unpack_from("<I", self.b, self.o)
            if self.o + 4 + n > len(self.b):
                raise VfxError(f"{name}: string past the end")
            self.d[name] = self.b[self.o + 4:self.o + 4 + n].decode("latin-1")
            self.o += 4 + n
        else:
            s = self.d[name].encode("latin-1")
            self.out += struct.pack("<I", len(s)) + s
        return self.d[name]

    def words(self, name: str, n: int):
        """``n`` u32 words kept as they are (fields not named yet)."""
        if self.reading:
            if self.o + 4 * n > len(self.b):
                raise VfxError(f"{name}: past the end")
            self.d[name] = list(struct.unpack_from(f"<{n}I", self.b, self.o))
            self.o += 4 * n
        else:
            self.out += struct.pack(f"<{n}I", *self.d[name])
        return self.d[name]

    def sub(self, name: str, fn) -> dict:
        """A nested structure written by a direct call (no markers)."""
        if self.reading:
            inner = _Io(self.names, self.versions, self.b)
            inner.o = self.o
            fn(inner)
            self.o = inner.o
            self.d[name] = inner.d
        else:
            inner = _Io(self.names, self.versions)
            inner.d = self.d[name]
            fn(inner)
            self.out += inner.out
        return self.d[name]

    def ids(self, name: str):
        """A pointer vector: u32 count, then that many object ids."""
        if self.reading:
            (n,) = struct.unpack_from("<I", self.b, self.o)
            self.d[name] = list(struct.unpack_from(f"<{n}I", self.b, self.o + 4))
            self.o += 4 + 4 * n
        else:
            v = self.d[name]
            self.out += struct.pack(f"<I{len(v)}I", len(v), *v)
        return self.d[name]

    def obj(self, name: str):
        """An inline object (MARK_BEGIN, class index, body, MARK_END)."""
        if self.reading:
            if self.b[self.o:self.o + 4] != _B:
                raise VfxError(f"{name}: no inline object at {self.o}")
            (ci,) = struct.unpack_from("<I", self.b, self.o + 4)
            cls = self.names[ci]
            fn = CLASSES.get(cls)
            if fn is None:
                end = _match_end(self.b, self.o)
                self.d[name] = Obj(cls, raw=self.b[self.o + 8:end])
                self.o = end + 4
            else:
                sub = _Io(self.names, self.versions, self.b)
                sub.o = self.o + 8
                fn(sub)
                if self.b[sub.o:sub.o + 4] != _E:
                    raise VfxError(f"{name} ({cls}): body did not end at its marker "
                                   f"({sub.o})")
                self.d[name] = Obj(cls, sub.d)
                self.o = sub.o + 4
        else:
            v: Obj = self.d[name]
            self.out += _B + struct.pack("<I", self.names.index(v.cls))
            if v.raw is not None:
                self.out += v.raw
            else:
                sub = _Io(self.names, self.versions)
                sub.d = v.fields
                CLASSES[v.cls](sub)
                self.out += sub.out
            self.out += _E
        return self.d[name]


def _match_end(b: bytes, at: int) -> int:
    """Offset of the MARK_END closing the inline object opening at ``at``."""
    depth, o = 0, at
    while o < len(b) - 3:
        w = b[o:o + 4]
        if w == _B:
            depth += 1
            o += 8                           # the marker and its class index
            continue
        if w == _E:
            depth -= 1
            if depth == 0:
                return o
            o += 4
            continue
        o += 1
    raise VfxError(f"no end for the inline object at {at}")


# ---- classes ------------------------------------------------------------------
# Each takes an _Io; parents first, as their Serialize calls them.

CLASSES: dict[str, Callable[[_Io], None]] = {}


def _cls(name: str):
    def reg(fn):
        CLASSES[name] = fn
        return fn
    return reg


def _vec(io: _Io, name: str, n: int) -> None:
    io.floats(name, n)


# root -------------------------------------------------------------------------

def _root(io: _Io) -> None:
    """oCScheduledVfxSettings (0x1406ba710), after oIResource's u32."""
    io.u32("resource")
    io.obj("settings")                    # oCVisualEffectSettings: the effect's settings
    io.obj("cinematic")                   # oCCinematic: when each plays
    if io.ver("oCScheduledVfxSettings") != 0:
        io.u8("loop")
    if io.ver("oCScheduledVfxSettings") >= 2:
        io.f32("rand_between_loop")


@_cls("oCVisualEffectSettings")
def _settings(io: _Io) -> None:
    """oIRsSettingsGroup (0x14048b190): the group's settings objects."""
    io.ids("items")


for _c in ("oCParticleModifiersSettings", "oCParticleEmittersSettings",
           "oCParticleRenderersSettings", "oCTrailModifiersSettings",
           "oCTrailEmittersSettings", "oCTrailRenderersSettings",
           "oCBeamModifiersSettings", "oCBeamEmittersSettings", "oCBeamRenderersSettings"):
    CLASSES[_c] = _settings


@_cls("oCCinematic")
def _cinematic(io: _Io) -> None:
    """0x1406cf8a0: its blocs, its length, a byte (v>=2)."""
    io.ids("blocs")
    if io.ver("oCCinematic") != 0:
        io.f32("length")
    if io.ver("oCCinematic") >= 2:
        io.u8("flag_1c")


def _cine_bloc(io: _Io) -> None:
    """oICineBloc (0x1406cfcd0): start, enabled, a name, a u32."""
    v = io.ver("oICineBloc")
    io.f32("start")
    if v != 0:
        io.u8("enabled")
    if 1 < v < 4:
        io.str("name")
    if v > 3:
        io.str("name")
    if v >= 3:
        io.u32("track")


def _vis_setting(io: _Io) -> None:
    """oIVisualEffectSetting (0x14059dbf0): its name (what blocs play)."""
    if io.ver("oIVisualEffectSetting") != 0:
        io.str("name")


# timeline blocs (objects) -------------------------------------------------------

@_cls("oCVfxControlCineBloc")
def _control_bloc(io: _Io) -> None:
    """0x140692a70: plays the setting ``target`` from ``start`` for ``duration``."""
    _cine_bloc(io)
    io.f32("duration")
    io.str("target")
    if io.ver("oCVfxControlCineBloc") != 0:
        io.u8("flag_50")


# particles ----------------------------------------------------------------------

@_cls("oCVisualEffectParticleSetting")
def _particle_setting(io: _Io) -> None:
    """0x14059caa0: a named particle system."""
    _vis_setting(io)
    io.obj("effect")


@_cls("oC3dParticleEffectSetting")
def _particle_effect(io: _Io) -> None:
    """0x14059f980: modifiers, emitters, renderers (inline lists of object ids)."""
    v = io.ver("oC3dParticleEffectSetting")
    if v == 0:
        io.u8("legacy_0")
    io.obj("modifiers")
    io.obj("emitters")
    io.obj("renderers")
    if v > 1:
        io.u8("flag_68")
    if v > 2:
        io.u32("value_70")
    if v >= 5:
        io.u32("mode_6c")                 # 0..1
    elif v > 3:
        io.u8("mode_6c")
    if v > 6:
        io.u8("flag_69")
    if v == 7:
        _vec(io, "legacy_7", 3)


def _ramp(io: _Io) -> None:
    """FUN_1404ec140: a colour ramp, keys of (t, r, g, b, a) between t0 and t1."""
    io.u32("head")
    io.f32("t0")
    io.f32("t1")
    if io.reading:
        (n,) = struct.unpack_from("<I", io.b, io.o)
        io.o += 4
        keys = []
        for _ in range(n):
            keys.append(list(struct.unpack_from("<5f", io.b, io.o)))
            io.o += 20
        io.d["keys"] = keys
    else:
        keys = io.d["keys"]
        io.out += struct.pack("<I", len(keys))
        for k in keys:
            io.out += struct.pack("<5f", *k)


def _curve(io: _Io) -> None:
    """FUN_1403669d0: a float curve: its mode, its keys (FUN_1404f9f20: each
    t, value, in-handle (t, v), out-handle (t, v), a byte, a u32), two bytes,
    then by mode a (lo, hi) range and a step."""
    mode = io.u32("mode")
    if io.reading:
        (n,) = struct.unpack_from("<I", io.b, io.o)
        io.o += 4
        keys = []
        for _ in range(n):
            f = list(struct.unpack_from("<6f", io.b, io.o))
            b, u = struct.unpack_from("<BI", io.b, io.o + 24)
            keys.append([*f, b, u])
            io.o += 29
        io.d["keys"] = keys
    else:
        keys = io.d["keys"]
        io.out += struct.pack("<I", len(keys))
        for k in keys:
            io.out += struct.pack("<6fBI", *k[:6], int(k[6]), int(k[7]))
    io.u8("flag_8")
    io.u8("flag_9")
    if mode:
        _vec(io, "range", 2)
    if mode >= 2:
        io.f32("step")


def _color_block(io: _Io, cls: str) -> None:
    """FUN_140588a20: a colour over life (start, end, or a ramp)."""
    v = io.ver(cls)
    if v > 0xd:
        io.u32("color_u32")
    io.u32("color_kind")                  # 0..3
    mode = io.u32("color_mode") if v >= 0xe else 0
    _vec(io, "color_start", 4)
    _vec(io, "color_end", 4)
    if mode >= 2:
        io.sub("color_ramp", _ramp)


def _emitter_base(io: _Io) -> None:
    """oI3dParticleEmitterSetting (0x140617be0)."""
    cls = "oI3dParticleEmitterSetting"
    v = io.ver(cls)
    io.f32("value_14")
    io.u8("flag_20")
    if v != 0:
        io.u32("value_18")
    if v > 1:
        _vec(io, "range_8", 2)
    if v == 3:
        _vec(io, "legacy_3", 3)
    if 5 <= v <= 7:
        _vec(io, "legacy_5", 3)
    if v > 5:
        io.u32("max_1c")
    if v > 6:
        io.f32("value_c0")
        io.u8("flag_21")
    if 8 <= v <= 10:
        _vec(io, "legacy_8", 4)
    if v > 7:
        _vec(io, "range_80", 2)
        _vec(io, "range_88", 2)
    if v < 0xd:
        if v == 0xc or v > 8:
            _vec(io, "legacy_c", 2)
    else:
        io.words("rate_90", 7)            # an object with its own Serialize
    if v > 10:
        if v == 0xb:
            _vec(io, "legacy_b", 8)
        else:
            _color_block(io, cls)
    if v >= 0xe:
        io.u8("flag_10")


@_cls("oC3dParticleEmitterSettings")
def _emitter(io: _Io) -> None:
    """0x140619a40: the base's fields, then the shape (``shape`` 0..6 and six
    numbers), directions, speed and the like."""
    _emitter_base(io)
    v = io.ver("oC3dParticleEmitterSettings")
    io.f32("value_cc")
    io.f32("value_d0")
    io.f32("value_d4")
    _vec(io, "vec_d8", 3)
    io.u32("shape")                       # 0..6
    _vec(io, "shape_104", 6)
    io.f32("value_11c")
    io.f32("value_120")
    io.u8("flag_124")
    if v == 1:
        io.f32("legacy_1")
    _vec(io, "vec_e4", 3)
    io.u8("flag_125")
    io.f32("value_100")
    io.u8("flag_126")
    if v != 0:
        _vec(io, "color_f0", 4)


# effectors (objects, in a modifiers list) ------------------------------------------

def _effector(io: _Io) -> None:
    """oI3dParticleEffectorSetting (0x1404ea170): its on switch."""
    io.u8("enabled")


@_cls("oC3dParticleEffectorSizeRampSettings")
def _size_ramp(io: _Io) -> None:
    """0x14061f3e0 (v>=3): size over life (a curve), a scale, a second curve,
    a byte."""
    _effector(io)
    v = io.ver("oC3dParticleEffectorSizeRampSettings")
    if v < 3:
        raise VfxError("size ramp below v3 is not supported")
    io.sub("size", _curve)
    io.f32("scale")
    io.sub("size_2", _curve)
    io.u8("flag_5c")


@_cls("oC3dParticleEffectorColorRampSettings")
def _color_ramp(io: _Io) -> None:
    """0x14061efd0: colour over life (a ramp), its output (v>=1)."""
    _effector(io)
    io.sub("ramp", _ramp)
    if io.ver("oC3dParticleEffectorColorRampSettings") != 0:
        io.u32("output")


@_cls("oC3dParticleEffectorAlphaRampSettings")
def _alpha_ramp(io: _Io) -> None:
    """0x14061ff80 (v>=3): opacity over life (a curve), then a byte, a u32
    pair (FUN_14032a140), the byte again and a u32 (v>=4)."""
    _effector(io)
    v = io.ver("oC3dParticleEffectorAlphaRampSettings")
    if v < 3:
        raise VfxError("alpha ramp below v3 is not supported")
    io.sub("alpha", _curve)
    io.u8("flag_68")
    io.words("pair_60", 2)
    io.u8("flag_68b")                     # read again, as the serializer does
    if v >= 4:
        io.u32("value_6c")


@_cls("oC3dParticleEffectorSubImageIndexSettings")
def _sub_image(io: _Io) -> None:
    """0x1406206a0 (v>=4): which frame of a flipbook texture, over life (a
    curve); its grid (u32 pairs) and rate."""
    _effector(io)
    v = io.ver("oC3dParticleEffectorSubImageIndexSettings")
    if v < 4:
        raise VfxError("sub-image below v4 is not supported")
    io.sub("frame", _curve)
    io.f32("value_local")
    io.words("grid_60", 2)
    io.u32("mode_10")
    io.words("pair_6c", 2)
    if v >= 5:
        io.f32("rate_68")


@_cls("oC3dParticleEffectorDampingSettings")
def _damping(io: _Io) -> None:
    """0x1406216c0 (v>=3): slows particles: three switches and a curve."""
    _effector(io)
    if io.ver("oC3dParticleEffectorDampingSettings") < 3:
        raise VfxError("damping below v3 is not supported")
    io.u8("apply_x")
    io.u8("apply_y")
    io.u8("apply_z")
    io.sub("damping", _curve)


@_cls("oC3dParticleEffectorCameraOffsetSettings")
def _camera_offset(io: _Io) -> None:
    """pushes particles toward the camera: three numbers."""
    _effector(io)
    _vec(io, "offset", 3)


def _simple(cls: str, *fields: tuple[str, str], doc: str = "") -> None:
    """An effector whose Serialize is its on switch then fixed fields."""
    def fn(io: _Io) -> None:
        _effector(io)
        for name, kind in fields:
            if kind == "f":
                io.f32(name)
            elif kind == "b":
                io.u8(name)
            elif kind == "u":
                io.u32(name)
    fn.__doc__ = doc
    CLASSES[cls] = fn


_simple("oC3dParticleEffectorOrientWithSpeedSettings", ("speed_ratio", "f"), ("width", "f"),
        ("static_size", "b"), doc="turns particles along their flight")
_simple("oC3dParticleEffectorSelfRotateSettings", ("speed_min", "f"), ("speed_max", "f"),
        doc="spins each particle")


@_cls("oC3dParticleEffectorForceFieldSettings")
def _force_field(io: _Io) -> None:
    """0x140624a50 (v>=3): a constant acceleration (m/s², Y up; the update
    0x1406247f0 adds ``force * dt`` to every particle's velocity), turned
    into the emitter's frame when ``local``. Shipped: [0, -5, 0] most."""
    _effector(io)
    if io.ver("oC3dParticleEffectorForceFieldSettings") < 3:
        raise VfxError("force field below v3 is not supported")
    _vec(io, "force", 3)
    io.u8("local")


# renderers (objects, in a renderers list) ------------------------------------------

def _renderer(io: _Io) -> None:
    """oI3dParticleRendererSetting (0x140627240): on, a flag, a sort value."""
    v = io.ver("oI3dParticleRendererSetting")
    io.u8("enabled")
    if v > 1:
        io.u8("flag_9")
    if v >= 2:
        io.f32("sort_c")


def _resource(io: _Io, name: str) -> None:
    """FUN_1401c1900: a resource as its root and path (``FX``, ``Textures\\x.png``)."""
    io.str(f"{name}_root")
    io.str(name)


@_cls("oI3dBillboardParticleRendererSettings")
def _billboard(io: _Io) -> None:
    """0x140627630: camera-facing quads drawn with a material; its blend mode
    (0..4) and a (u, v) pair."""
    _renderer(io)
    v = io.ver("oI3dBillboardParticleRendererSettings")
    if v == 0:
        raise VfxError("billboard v0 is not supported")
    _resource(io, "material")
    if v > 1:
        io.u32("blend")
    if v > 2:
        _vec(io, "uv_4c", 2)


@_cls("oI3dMeshParticleRendererSettings")
def _mesh_renderer(io: _Io) -> None:
    """0x1406296b0 (v7): draws ``mesh`` (a 3D-rooted .fbx: ``DecalCube_1x1``
    projects ``material`` onto the ground, others are slash arcs, feathers,
    shards ...) at every particle with ``material``; the particle's colour is
    fed to the shader parameter ``color_param`` (``u_color``). ``channels``
    is a fixed 4-entry u32 array (shipped 2,2,2,2 most). The trailing three
    floats are read by no Serialize branch seen (kept by name)."""
    _renderer(io)
    if io.ver("oI3dMeshParticleRendererSettings") != 7:
        raise VfxError("mesh renderer other than v7 is not supported")
    _resource(io, "mesh")
    _vec(io, "vec_48", 3)
    _resource(io, "material")
    io.str("color_param")
    io.u32("channel_count")
    io.words("channels", 4)
    io.str("param_b0")
    io.str("param_c0")
    io.str("param_118")
    io.str("param_128")
    _vec(io, "tail", 3)


@_cls("oC3dLightParticleRendererSettings")
def _light(io: _Io) -> None:
    """0x14062a690 (v>=3): each live particle (up to ``max``) lights the scene
    as a point light at its position in its own colour (the update 0x14062a0c0):
    ``intensity`` (shipped 2..50), radius = particle size × ``radius``, inner
    radius = that × ``inner``; drawn with ``material`` (Lights\\OmniLightToon)."""
    _renderer(io)
    if io.ver("oC3dLightParticleRendererSettings") < 3:
        raise VfxError("light renderer below v3 is not supported")
    io.f32("intensity")
    io.f32("value_50")
    io.f32("radius")
    io.f32("inner")
    io.u32("max")
    io.u8("flag_48")
    _resource(io, "material")


# trails ---------------------------------------------------------------------------
# A trail is a ribbon left behind a moving point (projectile streaks, dash arcs).
# Each class is its Serialize (vtable slot 3) with the version gates the shipped
# effects use (one version per class in all 2513); older layouts are refused.

CLASSES["oCVisualEffectTrailSetting"] = _particle_setting   # same Serialize, 0x14059caa0


@_cls("oC3dTrailEffectSetting")
def _trail_effect(io: _Io) -> None:
    """0x14059a5a0 (v2): modifiers, emitters (inline lists), a mode (0..1),
    a u32, a pair, then the renderers list."""
    if io.ver("oC3dTrailEffectSetting") != 2:
        raise VfxError("trail effect other than v2 is not supported")
    io.obj("modifiers")
    io.obj("emitters")
    io.u32("mode_68")
    io.u32("value_6c")
    _vec(io, "pair_70", 2)
    io.obj("renderers")


def _trail_emitter_base(io: _Io) -> None:
    """oI3dTrailEmitterSetting (0x140610bf0, v5): on, a vec3, three floats,
    a vec4, a mode (0..1, FUN_140635380), a float."""
    if io.ver("oI3dTrailEmitterSetting") != 5:
        raise VfxError("trail emitter base other than v5 is not supported")
    io.u8("enabled")
    _vec(io, "vec_c", 3)
    io.f32("value_18")
    io.f32("value_1c")
    io.f32("value_20")
    _vec(io, "vec_2c", 4)
    io.u32("mode_24")
    io.f32("value_28")


@_cls("oC3dTrailEmitterPointSettings")
def _trail_point(io: _Io) -> None:
    """0x1406118d0 (v2): the base only (v0/v1 carried legacy fields)."""
    if io.ver("oC3dTrailEmitterPointSettings") != 2:
        raise VfxError("trail point emitter other than v2 is not supported")
    _trail_emitter_base(io)


def _trail_renderer(io: _Io) -> None:
    """oI3dTrailRendererSetting (0x140616060): on, the material, a byte. The
    simple and smooth renderers write these themselves, then their own."""
    io.u8("enabled")
    _resource(io, "material")
    io.u8("flag_48")


@_cls("oC3dSimpleTrailRendererSetting")
def _simple_trail(io: _Io) -> None:
    """0x14045d020: the base's fields, a byte, a vec3."""
    _trail_renderer(io)
    io.u8("flag_50")
    _vec(io, "vec_54", 3)


@_cls("oC3dSmoothTrailRendererSetting")
def _smooth_trail(io: _Io) -> None:
    """0x14045d390: as the simple one, plus a float (v>=1)."""
    _simple_trail(io)
    if io.ver("oC3dSmoothTrailRendererSetting") != 0:
        io.f32("value_60")


@_cls("oC3dTrailEffectorColorRampSettings")
def _trail_color(io: _Io) -> None:
    """0x140612450: colour along the trail (a ramp, FUN_1404ec140)."""
    _effector(io)                         # oI3dTrailEffectorSetting: same 0x1404ea170
    io.sub("ramp", _ramp)


@_cls("oC3dTrailEffectorFadeTrailEndSettings")
def _trail_fade_end(io: _Io) -> None:
    """0x140615fd0: two floats (the object's +0x14, then +0x10)."""
    _effector(io)
    io.f32("value_14")
    io.f32("value_10")


@_cls("oC3dTrailEffectorSizeRampSettings")
def _trail_size(io: _Io) -> None:
    """0x140612710: width along the trail (a curve), a float."""
    _effector(io)
    io.sub("size", _curve)
    io.f32("value_58")


@_cls("oC3dTrailEmitterStickSettings")
def _trail_stick(io: _Io) -> None:
    """0x1406112c0 (v3): the base, a vec3 (v>1), a byte (v>=3)."""
    if io.ver("oC3dTrailEmitterStickSettings") != 3:
        raise VfxError("trail stick emitter other than v3 is not supported")
    _trail_emitter_base(io)
    _vec(io, "vec_40", 3)
    io.u8("flag_4c")


@_cls("oC3dTrailParticleRendererSettings")
def _trail_particles(io: _Io) -> None:
    """0x14045f990 (v2): a particle renderer (FUN_140627240) whose trail is an
    inline setting, then three floats (v<2 carried a material and a vec3)."""
    if io.ver("oC3dTrailParticleRendererSettings") != 2:
        raise VfxError("trail particle renderer other than v2 is not supported")
    _renderer(io)
    io.obj("trail")
    io.f32("segment_length_max")
    io.f32("persistence")
    io.f32("size_factor")


@_cls("oC3dTrailEffectorConstantSpeedSetting")
def _trail_constant_speed(io: _Io) -> None:
    """0x140613150: three floats, a byte (v>=1)."""
    _effector(io)
    _vec(io, "vec_14", 3)
    if io.ver("oC3dTrailEffectorConstantSpeedSetting") != 0:
        io.u8("flag_10")


@_cls("oC3dTrailEffectorForceFieldSettings")
def _trail_force(io: _Io) -> None:
    """0x140614d20: a force (x, y, z), a byte, as the particle force field."""
    _effector(io)
    _vec(io, "force", 3)
    io.u8("local")


@_cls("oC3dTrailEffectorRandomForceSettings")
def _trail_random_force(io: _Io) -> None:
    """0x140612ff0: a float, two vec3."""
    _effector(io)
    io.f32("value_10")
    _vec(io, "vec_14", 3)
    _vec(io, "vec_20", 3)


@_cls("oC3dTrailEffectorUvRampSettings")
def _trail_uv(io: _Io) -> None:
    """0x1406157e0: two curves, a pair, a byte, a float (v>=1)."""
    _effector(io)
    io.sub("curve_10", _curve)
    io.sub("curve_58", _curve)
    _vec(io, "pair_a0", 2)
    io.u8("flag_a8")
    if io.ver("oC3dTrailEffectorUvRampSettings") != 0:
        io.f32("value_ac")


@_cls("oC3dTrailEffectorAlphaRampSettings")
def _trail_alpha(io: _Io) -> None:
    """0x140612b10: opacity along the trail (a curve)."""
    _effector(io)
    io.sub("alpha", _curve)


@_cls("oC3dTrailEffectorSpeedNormSetting")
def _trail_speed_norm(io: _Io) -> None:
    """0x1406135d0: the speed every particle is held to (``m_fNorm``)."""
    _effector(io)
    io.f32("norm")


@_cls("oC3dTrailEffectorGravityAxisSettings")
def _trail_gravity_axis(io: _Io) -> None:
    """0x140614a10: a float, two vec3 (+0x1c, then +0x10), a curve."""
    _effector(io)
    io.f32("value_28")
    _vec(io, "vec_1c", 3)
    _vec(io, "vec_10", 3)
    io.sub("curve", _curve)


@_cls("oC3dTrailEffectorGravityPointSettings")
def _trail_gravity_point(io: _Io) -> None:
    """0x1406140a0: a float, a vec3, a curve."""
    _effector(io)
    io.f32("value_1c")
    _vec(io, "vec_10", 3)
    io.sub("curve", _curve)


# beams ----------------------------------------------------------------------------
# A beam is a strip between two points (lightning, tethers, lasers); same rules
# as the trails above.

CLASSES["oCVisualEffectBeamSetting"] = _particle_setting    # same Serialize, 0x14059caa0
CLASSES["oC3dBeamEffectorAlphaRampSetting"] = _trail_alpha  # same Serialize, 0x140612b10


@_cls("oC3dBeamEffectSetting")
def _beam_effect(io: _Io) -> None:
    """0x1405b2ad0 (v1): modifiers, emitters, renderers (inline lists), a u32
    (v0 added a vec3)."""
    if io.ver("oC3dBeamEffectSetting") != 1:
        raise VfxError("beam effect other than v1 is not supported")
    io.obj("modifiers")
    io.obj("emitters")
    io.obj("renderers")
    io.u32("value_68")


@_cls("oC3dBeamEmitterSettings")
def _beam_emitter(io: _Io) -> None:
    """0x14062cda0 (v1): oI3dBeamEmitterSetting's fields written inline (on, a
    float, a mode 0..1, a float, a vec4), two floats, four vec3, a byte, a
    float, a byte (v>=1)."""
    io.u8("enabled")
    io.f32("value_c")
    io.u32("mode_10")
    io.f32("value_14")
    _vec(io, "vec_18", 4)
    io.f32("value_28")
    io.f32("value_2c")
    _vec(io, "vec_30", 3)
    _vec(io, "vec_3c", 3)
    _vec(io, "vec_48", 3)
    _vec(io, "vec_54", 3)
    io.u8("flag_60")
    io.f32("value_64")
    if io.ver("oC3dBeamEmitterSettings") != 0:
        io.u8("flag_61")


@_cls("oC3dBillboardBeamRendererSetting")
def _beam_billboard(io: _Io) -> None:
    """0x14045e310: on, the material."""
    io.u8("enabled")
    _resource(io, "material")


@_cls("oC3dMeshBeamRendererSetting")
def _beam_mesh(io: _Io) -> None:
    """0x140630370: on, the material, a u32 (v0 wrote it through a check)."""
    io.u8("enabled")
    _resource(io, "material")
    io.u32("value_48")


@_cls("oC3dBeamEffectorColorRampSetting")
def _beam_color(io: _Io) -> None:
    """0x14062dfd0: colour along the beam (a ramp)."""
    _effector(io)                         # oI3dBeamEffectorSetting: same 0x1404ea170
    io.sub("ramp", _ramp)


@_cls("oC3dBeamEffectorFadeSetting")
def _beam_fade(io: _Io) -> None:
    """0x14062e630: two floats, a mode (0..1)."""
    _effector(io)
    io.f32("value_10")
    io.f32("value_14")
    io.u32("mode_18")


@_cls("oC3dBeamEffectorSizeRampSetting")
def _beam_size(io: _Io) -> None:
    """0x14062e3f0: width along the beam (a curve), a float (v>=1)."""
    _effector(io)
    io.sub("size", _curve)
    if io.ver("oC3dBeamEffectorSizeRampSetting") != 0:
        io.f32("value_58")


@_cls("oC3dBeamEffectorUvOffsetSetting")
def _beam_uv(io: _Io) -> None:
    """0x14062f2a0: two curves, then (v>=1) two pairs, a u32, a float, a pair."""
    _effector(io)
    io.sub("curve_30", _curve)
    io.sub("curve_78", _curve)
    if io.ver("oC3dBeamEffectorUvOffsetSetting") != 0:
        _vec(io, "pair_10", 2)
        _vec(io, "pair_18", 2)
        io.u32("value_20")
        io.f32("value_24")
        _vec(io, "pair_28", 2)


@_cls("oC3dBeamEffectorRandomOffsetSetting")
def _beam_random(io: _Io) -> None:
    """0x14062ec90: three floats, a vec3, a pair."""
    _effector(io)
    _vec(io, "vec_10", 3)
    _vec(io, "vec_1c", 3)
    _vec(io, "pair_28", 2)


@_cls("oC3dBeamEffectorOscillationSetting")
def _beam_oscillation(io: _Io) -> None:
    """0x14062fa10: a curve, a float, a mode (0..2), a byte."""
    _effector(io)
    io.sub("curve", _curve)
    io.f32("value_5c")
    io.u32("mode_58")
    io.u8("flag_60")


# the remaining particle classes, timeline blocs --------------------------------------

CLASSES["oC3dParticleEffectorForceSpeedNormSettings"] = _trail_speed_norm  # 0x1406135d0
CLASSES["oC3dParticleEffectorApplyParentColorSettings"] = _effector        # 0x1404ea170


def _ver_is(io: _Io, cls: str, v: int) -> None:
    if io.ver(cls) != v:
        raise VfxError(f"{cls} other than v{v} is not supported")


@_cls("oCStickTimeBloc")
def _stick_bloc(io: _Io) -> None:
    """0x1406d19d0 (first vtable; v1): a timeline bloc and nothing more (v0
    carried a string)."""
    _ver_is(io, "oCStickTimeBloc", 1)
    _cine_bloc(io)


@_cls("oCCineBlocCamShake")
def _cam_shake(io: _Io) -> None:
    """0x1408aa870 (v2): a timeline bloc, the shake (an inline object), then
    floats and two bytes."""
    _ver_is(io, "oCCineBlocCamShake", 2)
    _cine_bloc(io)
    io.obj("shake")
    io.f32("value_1cc")
    io.f32("value_1d0")
    io.u8("flag_1c0")
    io.u8("flag_1c1")
    io.f32("value_1c4")
    io.f32("value_1c8")


@_cls("oCCameraShake")
def _camera_shake(io: _Io) -> None:
    """0x1408aa110: seven axes (inline oCCameraShakeAxis)."""
    for axis in ("move_x", "move_y", "move_z", "roll_x", "roll_y", "roll_z", "fov"):
        io.obj(axis)


@_cls("oCCameraShakeAxis")
def _camera_shake_axis(io: _Io) -> None:
    """0x1408a98b0 (v2): amplitude and frequency (mean, bias), a byte
    (v>=1). v1 stored the biases in other units; v2 as read."""
    _ver_is(io, "oCCameraShakeAxis", 2)
    io.f32("amplitude_mean")
    io.f32("amplitude_bias")
    io.f32("frequency_mean")
    io.f32("frequency_bias")
    io.u8("inverse_sin_rand")


@_cls("oC3dParticleEmitterPointSettings")
def _emitter_point(io: _Io) -> None:
    """0x14061b250 (v4): the emitter base, a float, three vec3, a byte."""
    _ver_is(io, "oC3dParticleEmitterPointSettings", 4)
    _emitter_base(io)
    io.f32("value_c8")
    _vec(io, "vec_cc", 3)
    _vec(io, "vec_d8", 3)
    _vec(io, "vec_e4", 3)
    io.u8("flag_f0")


@_cls("oCDtSurfaceParticleEmitterSettings")
def _emitter_surface(io: _Io) -> None:
    """0x140295570 (v1): the emitter base, six floats."""
    _ver_is(io, "oCDtSurfaceParticleEmitterSettings", 1)
    _emitter_base(io)
    for off in ("c8", "cc", "d0", "d4", "d8", "dc"):
        io.f32(f"value_{off}")


@_cls("oC3dSubParticleRendererSettings")
def _sub_particles(io: _Io) -> None:
    """0x14062b670 (v3): a particle renderer that spawns a particle effect
    (an inline object) at each particle, and a byte."""
    _ver_is(io, "oC3dSubParticleRendererSettings", 3)
    _renderer(io)
    io.obj("effect")
    io.u8("flag_88")


@_cls("oC3dParticleEffectorRandomForceSettings")
def _random_force(io: _Io) -> None:
    """0x140622130 (v1): a float, two vec3, two floats."""
    _ver_is(io, "oC3dParticleEffectorRandomForceSettings", 1)
    _effector(io)
    io.f32("average_time")
    _vec(io, "force", 3)
    _vec(io, "vec_20", 3)
    io.f32("rotation_speed")
    io.f32("rotation_speed_bias")


@_cls("oC3dParticleEffectorGravityAxisSettings")
def _gravity_axis(io: _Io) -> None:
    """0x1406235a0 (v2): a pull toward a line: a float, two vec3, a curve, a
    byte."""
    _ver_is(io, "oC3dParticleEffectorGravityAxisSettings", 2)
    _effector(io)
    io.f32("force_factor")
    _vec(io, "axis", 3)
    _vec(io, "axis_position", 3)
    io.sub("force_over_time", _curve)
    io.u8("use_target_position")


@_cls("oC3dParticleEffectorGravityPointSettings")
def _gravity_point(io: _Io) -> None:
    """0x140622a40 (v2): a pull toward a point: a float, a vec3, a curve, a
    byte."""
    _ver_is(io, "oC3dParticleEffectorGravityPointSettings", 2)
    _effector(io)
    io.f32("force_factor")
    _vec(io, "point_position", 3)
    io.sub("force_over_time", _curve)
    io.u8("use_target_position")


@_cls("oC3dParticleEffectorForceOrientSettings")
def _force_orient(io: _Io) -> None:
    """0x140625ac0 (v3): a vec4, a byte (v1 had another byte between)."""
    _ver_is(io, "oC3dParticleEffectorForceOrientSettings", 3)
    _effector(io)
    _vec(io, "vec_10", 4)
    io.u8("on_start_only")


@_cls("oC3dParticleEffectorPhysicCollisionSettings")
def _physic_collision(io: _Io) -> None:
    """0x1408a40b0 (v1): bounce ratio, bounce damping, ray-cast radius, then
    the collider filter (FUN_140205f50: a u32 present-flag, the id when set,
    two 8-byte words)."""
    _ver_is(io, "oC3dParticleEffectorPhysicCollisionSettings", 1)
    _effector(io)
    io.f32("bounce_ratio")
    io.f32("bounce_damping_ratio")
    io.f32("ray_cast_radius")
    has = io.u32("collider_filter_set")
    if has & 0xFFFF:
        io.u32("collider_filter_id")
    io.u64("collider_filter_a")
    io.u64("collider_filter_b")


@_cls("oC3dParticleEffectorFadeNearCamSettings")
def _fade_near_cam(io: _Io) -> None:
    """0x14045c850: the fade interval (two distances)."""
    _effector(io)
    _vec(io, "fade_interval", 2)


@_cls("oC3dParticleEffectorApplyParentSpeedSettings")
def _parent_speed(io: _Io) -> None:
    """0x14061dac0 (v1): a byte, a float."""
    _ver_is(io, "oC3dParticleEffectorApplyParentSpeedSettings", 1)
    _effector(io)
    io.u8("flag_10")
    io.f32("value_14")


@_cls("oC3dParticleEffectorCollisionPlaneSettings")
def _collision_plane(io: _Io) -> None:
    """0x1406245a0 (v1): the plane's position and orientation (a quaternion),
    and whether it follows the target."""
    _ver_is(io, "oC3dParticleEffectorCollisionPlaneSettings", 1)
    _effector(io)
    _vec(io, "position", 3)
    _vec(io, "orientation", 4)
    io.u8("use_target_position")


@_cls("oC3dParticleEffectorColorConstantSettings")
def _color_constant(io: _Io) -> None:
    """0x140620be0 (v1): a colour (r, g, b, a), its output."""
    _ver_is(io, "oC3dParticleEffectorColorConstantSettings", 1)
    _effector(io)
    _vec(io, "color", 4)
    io.u32("output")


@_cls("oC3dParticleEffectorAlphaConstantSettings")
def _alpha_constant(io: _Io) -> None:
    """0x140620dd0 (v2): an opacity, a byte."""
    _ver_is(io, "oC3dParticleEffectorAlphaConstantSettings", 2)
    _effector(io)
    io.f32("alpha")
    io.u8("flag_10")


def _zone(io: _Io) -> None:
    """FUN_1404bec70 (format 2): a shape kind and its sizes, named by the
    engine's own labels: 0 box (vec3), 1 sphere radius, 2 cylinder radius and
    half height, 3 cone half angle and half height, 4 capsule radius and
    height."""
    if io.u32("format") != 2:
        raise VfxError("zone format other than 2 is not supported")
    kind = io.u32("kind")
    if kind == 1:
        io.f32("radius")
    elif kind in (2, 3, 4):
        io.f32("a")
        io.f32("b")
    else:
        _vec(io, "box", 3)


@_cls("oC3dParticleEffectorConstraintZoneSettings")
def _constraint_zone(io: _Io) -> None:
    """0x1406212c0: a zone, a float."""
    _effector(io)
    io.sub("zone", _zone)
    io.f32("value_3c")


@_cls("oC3dParticleEffectorRandomOrientSettings")
def _random_orient(io: _Io) -> None:
    """0x140626130 (v1): an angle range (min, max per axis), a byte."""
    _ver_is(io, "oC3dParticleEffectorRandomOrientSettings", 1)
    _effector(io)
    _vec(io, "angle_min", 3)
    _vec(io, "angle_max", 3)
    io.u8("on_start_only")


@_cls("oC3dParticleEffectorUvRampSettings")
def _uv_ramp(io: _Io) -> None:
    """0x140626c80 (v1): two curves, a pair, a byte (v0 stored other curves)."""
    _ver_is(io, "oC3dParticleEffectorUvRampSettings", 1)
    _effector(io)
    io.sub("curve_10", _curve)
    io.sub("curve_58", _curve)
    _vec(io, "pair_a0", 2)
    io.u8("flag_a8")


# ---- files ------------------------------------------------------------------------

@dataclass
class Vfx:
    cf: cooked.CookedFile
    objects: list[Obj]
    root: Obj

    @property
    def names(self) -> list[str]:
        return [c.name for c in self.cf.classes]


def _versions(cf: cooked.CookedFile) -> dict[str, int]:
    return {c.name: c.version_minor for c in cf.classes}


def decode(raw: bytes) -> Vfx:
    cf = cooked.parse(raw)
    names, versions = [c.name for c in cf.classes], _versions(cf)
    table = cf.sections[0].payload
    (n,) = struct.unpack_from("<I", table, 0)
    objects = []
    for k in range(n):
        payload = cf.sections[k + 1].payload
        (ci,) = struct.unpack_from("<I", payload, 0)
        cls = names[ci]
        fn = CLASSES.get(cls)
        if fn is None:
            objects.append(Obj(cls, raw=bytes(payload[4:])))
            continue
        io = _Io(names, versions, bytes(payload))
        io.o = 4
        fn(io)
        if io.o != len(payload):
            raise VfxError(f"object {k} ({cls}): {len(payload) - io.o} bytes unread")
        objects.append(Obj(cls, io.d))
    payload = bytes(cf.sections[-1].payload)
    io = _Io(names, versions, payload)
    _root(io)
    if io.o != len(payload):
        raise VfxError(f"root: {len(payload) - io.o} bytes unread")
    return Vfx(cf, objects, Obj(names[0], io.d))


def encode(v: Vfx) -> bytes:
    names, versions = v.names, _versions(v.cf)
    table = struct.pack("<I", len(v.objects)) + b"".join(
        struct.pack("<I", names.index(o.cls)) for o in v.objects)
    sections = [cooked.Section(table)]
    for o in v.objects:
        head = struct.pack("<I", names.index(o.cls))
        if o.raw is not None:
            sections.append(cooked.Section(head + o.raw))
            continue
        io = _Io(names, versions)
        io.d = o.fields
        CLASSES[o.cls](io)
        sections.append(cooked.Section(head + bytes(io.out)))
    io = _Io(names, versions)
    io.d = v.root.fields
    _root(io)
    sections.append(cooked.Section(bytes(io.out)))
    v.cf.sections = sections
    return cooked.emit(v.cf)


__all__ = ["CLASSES", "Obj", "Vfx", "VfxError", "decode", "encode"]
