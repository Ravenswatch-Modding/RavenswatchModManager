"""Write the parts of a beam: a line from a node to the first wall ahead, which
hits every enemy on it again and again until its timer ends."""

from __future__ import annotations

from . import effect as FX
from . import entity_parts as P
from . import talent_writer as TW
from . import targeting as T
from . import teleport as TP
from .companion import _ADD_VEC, _READ_OP, _READ_VEC_OP, _WORLD_POSITION, _operation

#: The game's shared beam, which a Nightmare Tentacle draws between two places
#: the same way.
LOOK = "Settings\\FX\\Common_FX\\Basic_Beam_Loop.vfx.ot"
#: An operation: the direction from one place to another.
_DIRECTION = 0x17B29EA2
#: Accessor: how far a raycast got.
_RAY_LENGTH = 0x1B5E390A
#: The beam's end is drawn this far above the ground.
_END_HEIGHT = 1.0
_ZERO = P.Num.f32(0)


def _vec3(source: P.Link, key: int) -> P.Num:
    return P.Num(P.VEC3, bytes(12), source=source, key=key)


def write(w: TW.TalentWriter, name: str, *, start: P.Link, damage: P.Link, reach: float,
          width: float, seconds: float, tick: float) -> None:
    """A beam along the 3d node ``start`` for ``seconds``, at most ``reach``
    metres long, that deals ``damage`` every ``tick`` seconds. ``State`` is the
    beam, and ``Timer`` ends it: whoever starts it switches both on."""
    def part(what: str) -> str:
        return f"{name} {what}"

    here = w.transform()
    at_start = w.locator(here, node=start)
    far = w._add(TW._VALUE, part("Range"), {"value": P.Num.f32(reach), "flag": 0}, flags=0x101)
    ahead = w.transform((_ZERO, _ZERO, w._read(far, TW.READ_VALUE, P.Num.f32(reach))))
    wall = TP.raycast(w, part("Wall Raycast"), at_start, w.locator(ahead, node=start),
                      TP.WALLS, flags=TW.PERSISTENT)
    ground = TP.ground_below(w, part("End Raycast"), _vec3(wall, TP.RAY_END), 10, TP.GROUND,
                             flags=TW.PERSISTENT)
    end_pos = _operation(w, part("End Pos Op"), _ADD_VEC, _vec3(ground, TP.RAY_END),
                         P.Num.vec3(0, _END_HEIGHT, 0), flags=TW.PERSISTENT)
    end = _vec3(end_pos, _READ_VEC_OP)
    direction = _operation(w, part("Dir Op"), _DIRECTION, _vec3(start, _WORLD_POSITION), end,
                           flags=TW.PERSISTENT)
    facing = P.Num(P.VEC3, P.Num.vec3(0, 0, 1).value, source=direction, key=_READ_VEC_OP)
    tip = w.add("oCEntityCpnt3dNodeSettings", part("End"), {
        "transform_mode": 1, "parent": w.node_locator(), "transform": here,
        "locator": w.locator(here, position=end, facing=facing),
        "enabled": w._bool(True), "always_update": True}, flags=TW.PERSISTENT, group=w.group)

    top, bottom = T.height_band(w, name, _vec3(ground, TP.RAY_END))
    targets = T.enemies_between(w, part("Traverser"), [
        T.line(w, P.Num.f32(width), w._read(wall, _RAY_LENGTH, _ZERO), at_start)],
        top=w._read(top, _READ_OP, _ZERO), bottom=w._read(bottom, _READ_OP, _ZERO))
    hits = w.sub("oCEntityGpnAttackSettings", b"".join(
        P.link_bytes(link, w.ci) for link in (damage, targets, P.NO_LINK)))
    attack = w.add("oCEntityCpntZoneAttackSettings", part("Attack"), {
        "on_entity_hit": P.NO_LINK, "on_miss": P.NO_LINK, "on_update": P.NO_LINK,
        "hit_once": False, "hit_interval": P.Num.f32(tick), "attacks": [hits]},
        flags=TW.EVENT, group=w.group, mode=0)
    look = FX.play(w, part("Fx"), LOOK,
                   w.locator(here, position=_vec3(start, _WORLD_POSITION), facing=facing),
                   w.locator(here, position=end))

    state = w.state(part("State"), flags=TW.PERSISTENT, while_active=[
        start, far, wall, ground, top, bottom, end_pos, direction, tip, targets, attack, look])
    stop = w.state(part("End Event"), deactivates=[state])
    w.timer(part("Timer"), seconds, P.NO_LINK)
    w.ef.set_ref(part("Timer"), "on_end", stop.path.rsplit("\\", 1)[1])
