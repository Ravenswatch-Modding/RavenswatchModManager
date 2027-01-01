"""Write the part that plays a visual effect, from field values."""

from __future__ import annotations

from . import entity_parts as P
from . import talent_writer as TW

_FX = "oCEntityCpntFxSettings"
_ON, _OFF = P.Num(P.BOOL, b"\x01"), P.Num(P.BOOL, b"\x00")


def play(w: TW.TalentWriter, name: str, vfx: str, at: bytes, to: bytes, *,
         flags: int = TW.PERSISTENT) -> P.Link:
    """Play the effect ``vfx`` (a ``.vfx.ot`` path) at the 3D locator ``at``, and
    move it along. ``to`` is its second place, where a beam ends. Switched off,
    it plays its own ending."""
    setup = w.sub("oCEntityCpntFxSetup", P._lstr("FX") + P._lstr(vfx) + b"\x00"
                  + P.num_bytes(_ON, w.ci) + at + to)
    return w.add(_FX, name, {"effects": [setup], "stop_at_once": _OFF, "stop_on_despawn?": _OFF,
                             "enabled": _ON}, flags=flags, group=w.group)
