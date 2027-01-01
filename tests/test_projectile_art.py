"""The mesh and material of a hero's own projectile (engine/projectile_art.py):
nothing of a shipped hero's is in them, and a projectile looks and sits as it
did when both were cooked over Red's dagger."""

from __future__ import annotations

import re
import struct

import pytest
from test_hero_kind import _png
from test_step_donors import _ART, _ASSET, _HERO, CLIP, RIG, needs_game

from rsmm.engine import attack_build as AB
from rsmm.engine import cooked, corpus, gltf
from rsmm.engine import geometry_cook as GC
from rsmm.engine import projectile_art as PA
from rsmm.engine import prop_cook as PC
from rsmm.engine import rsc_cache as RC
from rsmm.engine.cooked_schemas import geometry as G
from rsmm.sdk.content import ContentDef
from rsmm.sdk.kinds import heros

_DAGGER = "Characters\\Heroes\\RED\\Textures\\T_Red_Dagger_{}.tga"
_MAPS = [("ALB",), ("ALB", "MRA"), ("ALB", "NRM"), ("ALB", "MRA", "NRM")]


def _glb(points) -> bytes:
    b = gltf.GlbBuilder()
    at = {"POSITION": b.add_positions(points), "TEXCOORD_0": b.add_vec2(
              [(0, 0), (1, 0), (0, 1), (1, 1)]),
          "NORMAL": b.add_vec3([(0, 1, 0), (1, 0, 0), (0, 0, 1), (0.6, 0.8, 0)])}
    m = b.add_mesh(gltf.Mesh(name="t", primitives=[gltf.Primitive(
        attributes=at, indices=b.add_indices([0, 1, 2, 0, 1, 3, 0, 2, 3, 1, 2, 3]))]))
    b.add_node(gltf.Node(name="t", mesh=m), is_root=True)
    return b.build_glb()


@needs_game
def test_the_material_is_the_daggers_byte_for_byte():
    """Same shader, same settings, same glow: given the dagger's textures it
    is the dagger's own file."""
    raw, _ = PA.material({s: _DAGGER.format(s) for s in ("ALB", "MRA", "NRM")})
    assert raw == corpus.read(PC.art_cooked_path(AB.TEMPLATE_MAT))


@needs_game
@pytest.mark.parametrize("slots", _MAPS)
def test_with_an_albedo_it_is_the_material_the_dagger_gave(slots):
    """The maps left out were the engine's neutral ones then too."""
    mine = {s: f"Characters\\X\\T_{s}.tga" for s in slots}
    left = {s: PA.PLAIN[s] for s in ("MRA", "NRM") if s not in mine}
    wears = {**mine, **{s: p[1] for s, p in left.items()}}
    was = PC.clone_material(
        corpus.read(PC.art_cooked_path(AB.TEMPLATE_MAT)),
        {_DAGGER.format(s): ref for s, ref in wears.items()},
        {_DAGGER.format(s): p[0] for s, p in left.items()})
    assert PA.material(mine)[0] == was


@needs_game
@pytest.mark.parametrize("slots", [(), ("MRA",), ("NRM",), ("MRA", "NRM")])
def test_without_an_albedo_it_is_plain_grey_and_does_not_glow(slots):
    raw, textures = PA.material({s: f"Characters\\X\\T_{s}.tga" for s in slots})
    grey, dark = PA.PLAIN["ALB"], PA.PLAIN["EMI"]
    refs = PC._refs_doc("oCMaterial", raw)[1]["asset_refs"]
    assert (refs[0], refs[3]) == (grey[1], dark[1])
    assert {grey, dark} <= set(textures)
    assert set(refs[:4]) == {ref for _root, ref in textures}


@needs_game
@pytest.mark.parametrize("scale", [1.0, 0.35, 2.5])
@pytest.mark.parametrize("points", [
    [(0, 0, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0)],
    [(3, 5, -2), (3.2, 5, -2), (3, 5, -1.9), (3, 7, -2)],          # tall, far off centre
    [(-2, -1, 0), (2, -1, 0), (0, -1, 0.3), (0, -0.8, 0)],         # wide
])
def test_a_model_sits_where_it_sat_on_the_dagger(points, scale):
    """Position, size, normals and bounds: all but the small material a mesh
    carries, which named the dagger's texture."""
    glb = _glb(points)
    was = PC.cook_model(glb, corpus.read(PC.art_cooked_path(AB.TEMPLATE_MESH)),
                        transform={"fit": "none", "scale": scale, "skin": "rigid"})
    now = PA.cook_mesh(glb, scale)

    def shape(raw):
        secs = [s.payload for s in cooked.parse(raw).sections]
        main = next(p for p in secs if GC._find_records(p))
        (sub,) = G._parse_meshbuffers(main)
        # its tangents, and how often its own bounds are stored
        return (sub, [p for p in secs if GC._layer_vertex_count(p) is not None],
                main.count(struct.pack("<6f", *GC._bbox6(sub.positions))))
    assert shape(now) == shape(was)
    assert shape(now)[1] and shape(now)[2]


def test_a_place_needs_the_models_own_size():
    with pytest.raises(ValueError, match="fit"):
        GC.swap_geometry(b"", b"", {"at": [0, 0, 0]})


@needs_game
@pytest.mark.parametrize("maps", [
    (), ("albedo",), ("mra",), ("normal",), ("albedo", "mra", "normal")])
def test_a_built_projectiles_art_names_no_heros_asset(tmp_path, maps):
    """In the cooked files themselves: the mod's own, or a shared asset the
    hero preloads."""
    _png(tmp_path / "art" / "p.png")
    (tmp_path / "art" / "p.glb").write_bytes(_glb([(0, 0, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0)]))
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": RIG, "mesh": f"{_ART}Romeo_GEO.fbx", "material": f"{_ART}Textures\\M_Romeo.mat.ot",
        "projectiles": {"Bolt": {"model": "art/p.glb", **dict.fromkeys(maps, "art/p.png")}},
        "abilities": {"power": {"clip": CLIP, "steps": [{"fire": "own:Bolt"}]}}}}),
        tmp_path / "assets")
    art = [f for f in files if re.match(r"(M_)?Solo_Bolt.*\.(Material|Geometry)\.gen$", f.name)]
    assert len(art) == (2 if maps else 1)
    named = {r.decode() for f in art for r in _ASSET.findall(f.read_bytes())}
    own = {f.name.split(".")[0] for f in files}
    assert named
    assert not [r for r in named if _HERO.search(r)
                and re.split(r"[\\/]", r)[-1].split(".")[0] not in own]
    cache = next(f for f in files if f.name == "Solo.herodef.UsedRscCache.ot")
    listed = {ln.split("|")[1] for ln in RC.parse(cache.read_bytes()) if ln.count("|") == 2}
    material = [f for f in art if f.name.endswith(".Material.gen")]
    assert not [r for f in material for r in
                PC._refs_doc("oCMaterial", f.read_bytes())[1]["asset_refs"] if r not in listed]
