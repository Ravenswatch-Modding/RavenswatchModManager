"""Write the parts that move the hero to another place at once.

A *teleport* puts the hero on a place, which it snaps to ground the hero can
walk on through a *pathfinding profile*. A *raycast* finds that place: one ray
ahead that stops at a wall, one straight down that finds the ground.
"""

from __future__ import annotations

import struct

from . import entity_parts as P
from . import talent_writer as TW
from . import targeting as T
from .item_effect import _locator_3d

_TELEPORT = "oCEntityCpntTeleportSettings"
_PROFILE = "oCEntityCpntPathfindingProfileSettings"
_RAYCAST = "oCEntityCpntCollisionRaycastSettings"
#: Accessors: where a raycast ended, and a selector's vector.
RAY_END, _READ_VEC3 = 0x0FD28686, 0x0FD2C967
#: What a ray stops at, as the shipped raycasts that do each job have it.
WALLS, GROUND, GROUND_UNDER_ENEMY = 2, 0x21, 1
#: The one filter every shipped profile has (``entity_fields.SCHEMAS``).
_ANY_GROUND = (bytes.fromhex("03000000 3f3f00 03000000 003f00 06000000")
               + struct.pack("<6f", *[1.0] * 6))


def _vec3(source: P.Link, key: int) -> P.Num:
    return P.Num(P.VEC3, bytes(12), source=source, key=key)


def _moved(w: P.PartWriter, up: float, ahead: P.Num | None = None,
           position: P.Num | None = None) -> bytes:
    """A 3D locator ``up`` metres above ``position`` (by default the entity) and
    ``ahead`` metres in front of it."""
    zero = P.Num.f32(0)
    return w.locator(w.transform((zero, P.Num.f32(up), ahead or zero)), position=position)


def raycast(w: TW.TalentWriter, name: str, start: bytes, end: bytes, stops_at: int, *,
            flags: int = TW.EVENT, mode: int = 1) -> P.Link:
    """A ray from the 3D locator ``start`` to ``end``, ending early at the first
    thing ``stops_at`` names."""
    return w.add(_RAYCAST, name, {
        "start": start, "end": end, "filter_version": 1, "filter_preset": 0xFFFFFFFF,
        "filter_group?": 8, "filter_group_high?": 0, "filter_mask?": stops_at,
        "filter_mask_high?": 0, "on_hit": P.Link()}, flags=flags, group=w.group, mode=mode)


def ground_below(w: TW.TalentWriter, name: str, place: P.Num, reach: float, stops_at: int,
                 *, flags: int = TW.EVENT, mode: int = 1) -> P.Link:
    """The ground at ``place``: a ray from ``reach`` metres above to as far below."""
    return raycast(w, name, _moved(w, reach, position=place), _moved(w, -reach, position=place),
                   stops_at, flags=flags, mode=mode)


def _teleport(w: TW.TalentWriter, name: str, to: P.Num) -> P.Link:
    """Move the hero to ``to``, on ground it can walk on."""
    profile = w.add(_PROFILE, f"{name} Profile", {
        "agent_radius": P.Num.f32(0.5), "search_extent": 25.0, "filter": _ANY_GROUND},
        flags=0x101, group=w.group, mode=0)
    hero = w.sub("oCSelfEntityCollectorSettings", P.num_bytes(w._bool(True), w.ci))
    return w.add(_TELEPORT, name, {
        "destination": _locator_3d(w, to), "teleported": w.ids(TW._COLLECTORS, [hero]),
        "as_move?": True, "pathfinding": profile, "duration": P.Num.f32(0),
        "keep_rotation": False}, flags=TW.EVENT, group=w.group, mode=0)


def forward(w: TW.TalentWriter, name: str, distance: P.Num) -> list[P.Link]:
    """Teleport the hero ``distance`` metres ahead, or to the first wall. Returns
    the parts to switch on, in order."""
    ground = w.link(f"{name} Ground", _RAYCAST, w.group)
    go = _teleport(w, name, _vec3(ground, RAY_END))
    # The ray runs half a metre up, over what the hero can step on.
    wall = raycast(w, f"{name} Wall", _moved(w, 0.5), _moved(w, 0.5, distance), WALLS,
                   flags=TW.PERSISTENT)
    ground_below(w, f"{name} Ground", _vec3(wall, RAY_END), 10, GROUND)
    return [wall, ground, go]


def to_enemy(w: TW.TalentWriter, name: str, distance: float) -> P.Link:
    """Teleport the hero to an enemy within ``distance`` metres; nothing happens
    when there is none. Returns the one-frame state that starts it.

    ``Start`` searches, and ``Gate`` runs ``Go`` if that found one. ``Go`` stores
    where the enemy stands, finds the ground there and teleports."""
    found = w.link(f"{name} Has First", TW._STATE, w.group)
    ground = w.link(f"{name} Ground", _RAYCAST, w.group)
    search = {r: f"{name} {r}" for r in ("Radius", "Max Targets", "Traverser")}
    go = _teleport(w, name, _vec3(ground, RAY_END))
    target = T.pick(w, {**search, "Target Computer": f"{name} Computer"}, radius=distance,
                    count=1, repeat=False, while_has_target=found)
    w.state(f"{name} Has First", flags=TW.PERSISTENT)
    place = w._selector(f"{name} Pos Store", [
        w._entry(w._bool(True), _vec3(target, T.TARGET_POSITION))],
        value_type=P.VEC3, flags=TW.EVENT)
    ground_below(w, f"{name} Ground", _vec3(place, _READ_VEC3), 20, GROUND_UNDER_ENEMY, mode=0)
    run = T.event(w, f"{name} Go", activates=[place, ground, go],
                  on_exit_deactivate=[target, found])
    gate = T.gate(w, f"{name} Gate", found, then=run)
    return T.event(w, f"{name} Start", on_enter_deactivate=[target, found], activates=[
        *(w.link(n, c, w.group) for n, c in zip(
            search.values(), (TW._VALUE, TW._VALUE, T._TRAVERSER), strict=True)), target, gate])
