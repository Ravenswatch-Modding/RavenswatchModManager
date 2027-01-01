"""The mesh and material of a projectile of a hero's own, cooked from the mod's
files over shared assets, so nothing of a shipped hero's is in them.

The mesh template lends its vertex layout. The material is written on the
game's plain grey one: the mod's maps, and the three settings the grey one
lacks and a glowing thrown prop has.
"""

from __future__ import annotations

import struct

from . import cooked, corpus
from . import entity_parts as P
from . import prop_cook as PC

#: An enemy's thrown rock: one rigid piece with the layout of a thrown prop.
MESH = "Characters\\Enemies\\MarshGhouls\\MarshGhoul_Rock_Projectile.fbx"
#: Plain grey on the characters' shader, for a mesh without a skeleton.
MATERIAL = "Characters\\Character_Static_Grey.mat.ot"
#: Where every model is placed: the average of its points on X and Z, its
#: lowest one on Y. Mods are tuned to this spot, so it must not follow the
#: template's own shape.
PLACE = (0.00010106106809739651, -0.19488750398159027, -0.0025212179813538464)

#: Map -> (folder it is cooked under, file) where the mod brings none: grey,
#: rough, flat, no glow.
PLAIN = {"ALB": ("samples", "Textures\\Gray192.png"),
         "MRA": ("samples", "Dielectric_Rough.tga"),
         "NRM": ("samples", "Textures\\NoNormal.png"),
         "EMI": ("FX", "Textures\\Shapes\\Square_Black.png")}

_TEXTURE, _FLOAT, _VEC4 = 4, 6, 7           # a parameter's class in the class table
_VEC4_CLASS = cooked.ClassDef("oCVec4ShaderParam", 40090579, 1, 0, 1941981)
# The ids the shader knows its parameters by, as shipped materials store them.
_GLOW = struct.pack("<2I", _FLOAT, 0) + P._lstr("u_Emissive_power") \
    + bytes.fromhex("15911618") + struct.pack("<f", 1)
_FRESNEL = struct.pack("<2I", _VEC4, 0) + P._lstr("u_Fresnel") \
    + bytes.fromhex("77c5a277") + struct.pack("<4f", 0, 0, 0, 0)


class ProjectileArtError(ValueError):
    pass


def cook_mesh(glb: bytes, scale: float = 1.0) -> bytes:
    """The mod's model as a cooked mesh, at its own size times ``scale``."""
    # One rigid piece: weights borrowed from a template tear a shape that does
    # not overlap it.
    return PC.cook_model(glb, _shipped(MESH), transform={
        "fit": "none", "scale": scale, "skin": "rigid", "at": list(PLACE)})


def material(maps: dict[str, str]) -> tuple[bytes, list[tuple[str, str]]]:
    """A material wearing ``maps`` (``ALB`` / ``MRA`` / ``NRM`` -> a texture of
    the mod's), and every ``(folder, texture)`` it names for the preload cache.
    It glows with its own albedo; without one it is plain grey and does not."""
    wears = {k: ("3D", maps[k]) if k in maps else plain for k, plain in PLAIN.items()}
    if "ALB" in maps:
        wears["EMI"] = wears["ALB"]
    cf = cooked.parse(_shipped(MATERIAL))
    head, alb, mra, nrm, emi, stencil, noise, noise_scale, tail = (
        s.payload for s in cf.sections)
    for slot, old in zip(PLAIN, (alb, mra, nrm, emi), strict=True):
        root, plain = PLAIN[slot]
        if not old.endswith(P._lstr(root) + P._lstr(plain)):
            raise ProjectileArtError(f"{MATERIAL}: its {slot} map is not {plain}")
    params = [_repoint(old, PLAIN[slot], wears[slot])
              for slot, old in zip(PLAIN, (alb, mra, nrm, emi), strict=True)]
    params += [_GLOW, stencil, _FRESNEL, noise, noise_scale]
    if len(cf.classes) != _VEC4 or struct.unpack_from("<8I", head) != (
            7, *[_TEXTURE] * 4, _FLOAT, _TEXTURE, _FLOAT):
        raise ProjectileArtError(f"{MATERIAL} no longer has the seven parameters read here")
    cf.classes.append(_VEC4_CLASS)
    kinds = [struct.unpack_from("<I", p)[0] for p in params]
    cf.sections = [cooked.Section(payload=p) for p in (
        struct.pack(f"<{len(kinds) + 1}I", len(kinds), *kinds), *params,
        _render_setting(_count(tail, 7, len(kinds))))]
    return cooked.emit(cf), list(dict.fromkeys(wears.values()))


def _shipped(ref: str) -> bytes:
    raw = corpus.read(PC.art_cooked_path(ref))
    if raw is None:
        raise ProjectileArtError(f"{ref} is not in the game files")
    return raw


def _repoint(param: bytes, old: tuple[str, str], new: tuple[str, str]) -> bytes:
    tail = P._lstr(old[0]) + P._lstr(old[1])
    return param[:-len(tail)] + P._lstr(new[0]) + P._lstr(new[1])


def _count(tail: bytes, old: int, new: int) -> bytes:
    """The parameter list the material ends with, ``new`` long."""
    was = struct.pack(f"<{old + 1}I", old, *range(old))
    if tail.count(was) != 1:
        raise ProjectileArtError(f"{MATERIAL}: no single list of its {old} parameters")
    return tail.replace(was, struct.pack(f"<{new + 1}I", new, *range(new)))


def _render_setting(tail: bytes) -> bytes:
    """The third render setting at 2, as on the thrown props: the grey material
    has 0. Kept because a projectile's look was settled with it."""
    shader = P._lstr("Dt_Textured_Characters.px.ot")
    at = tail.find(shader) + len(shader)
    if at < len(shader) or struct.unpack_from("<3I", tail, at) != (2, 2, 0):
        raise ProjectileArtError(f"{MATERIAL}: its render settings changed")
    return tail[:at + 8] + struct.pack("<I", 2) + tail[at + 12:]
