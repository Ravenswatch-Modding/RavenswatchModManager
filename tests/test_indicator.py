"""A button's range ring is written (``hero_ability.indicator``), not copied.

It replaces a copy of Kintaro's ultimate target border. His file is only the
reference here: no build reads it (``tests/test_step_donors.py``)."""

from __future__ import annotations

import pytest

from rsmm.engine import corpus
from rsmm.engine import entity_graph as EG
from rsmm.engine import entity_parts as P
from rsmm.engine import hero_ability as HA
from rsmm.engine.entity_graph_edit import EntityFile

_RING = "Ultimate Ability 1 Target Border Line Mesh"


def _file(ref: str) -> EntityFile:
    raw = corpus.read(f"EntitySettings/{ref}.entity.ot.EntitySettingsResource.gen")
    if raw is None:
        pytest.skip(f"{ref} not available (no mirror or game install)")
    return EntityFile(raw, ref.rsplit("/", 1)[-1])


def _ring(ef: EntityFile, **spec) -> dict:
    name = HA.indicator(ef, spec, tag="T", group="G", seed="s")
    c = EntityFile(ef.to_bytes(), ef.name).component(name)
    return {**P.decode(c), "_flags": c.flags, "_part": c}


def _words(part: EG.Component, field: str) -> list[str]:
    from rsmm.engine import entity_fields as EF
    f = EF.named(part, field)
    sub = EG.Component(0, part.cls, "", "", b"", None, body=part.body[f.offset:f.offset + f.size],
                       classes=part.classes)
    return [t.text for t in EG.tokens(sub)]


def test_the_written_ring_is_kintaros_but_for_what_it_shows():
    ef = _file("Heroes/Hero_Kintaro/Hero_Kintaro_FX")
    c = ef.component(_RING)
    shipped, ring = P.decode(c), _ring(ef, radius=2.0)
    assert ring.pop("_flags") == c.flags
    ring.pop("_part")
    changed = {k: (shipped[k], ring[k]) for k in shipped if shipped[k] != ring[k]}
    assert set(changed) == {
        "transform",                # unused: a part in mode 1 is placed by its locator
        "locator",                  # test_it_stands_ahead_of_the_hero
        "has_color", "color",       # its material is tinted by the part, his by itself
        "scale", "scale_y",         # his reads his radius; scale_y is unused (uniform_scale)
        "materials"}                # the game's zone ring, not his
    assert shipped["transform_mode"] == ring["transform_mode"] == 1
    assert shipped["uniform_scale"] == ring["uniform_scale"] == 1


def test_it_stands_ahead_of_the_hero():
    """The locator's modes (docs/_re/rw-mod-studio/LOCATOR_RUNTIME.md): placed on
    the hero (0), turned with them (0: his is fixed to the world, where "ahead"
    is always north), at a size of its own (1), and its offset and size set."""
    ef = _file("Heroes/Hero_Kintaro/Hero_Kintaro_FX")
    shipped = _words(ef.component(_RING), "locator")
    ring = _words(_ring(ef, forward=2.5)["_part"], "locator")
    assert len(ring) == len(shipped)
    differ = {i: (a, b) for i, (a, b) in enumerate(zip(shipped, ring, strict=True)) if a != b}
    got = list(differ.values())
    assert got.pop(0) == (
        f"[3d graphic object] Hero_Kintaro_FX\\Ability Ultimate 1/Target\\{_RING[:-9]}Mesh",
        "(none)")                                                   # on the hero
    assert got == [("02 00 00 00", "00 00 00 00"),                  # turned with the hero
                   ("f32 2.2", "f32 1"),                            # sized by `scale` alone
                   ("00 00 00 00", "01 00 00 00"),                  # the offset is set
                   ("f32 0", "f32 2.5")]


@pytest.mark.parametrize("radius", [0.2, 3.0, 30.0])
def test_its_ring_is_drawn_at_the_radius(radius):
    """Measured on the mask the material samples outward from the middle: its
    first drawn row is the ring, at ``1 - row / rows`` of the half width."""
    from rsmm.engine import character_export as CE
    from rsmm.engine import image
    ef = _file("Heroes/Hero_Kintaro/Hero_Kintaro_FX")
    png = CE.texture_png("Textures\\Warnings\\Basic_Circle_Warning.png", root="FX")
    if png is None:
        pytest.skip("the ring's mask is not available")
    w, h, px = image.decode_png(png)
    alpha = [px[(y * w + w // 2) * 4 + 3] for y in range(h)]
    edge = 1 - alpha.index(max(alpha)) / h
    width = _ring(ef, radius=radius)["scale"].number()
    assert edge * width / 2 == pytest.approx(radius, rel=0.03)


def test_its_tint_is_the_start_areas_unless_one_is_given():
    ef = _file("Heroes/Hero_Kintaro/Hero_Kintaro_FX")
    safe = P.decode(_file("Objects/Starting_Safe_Zone").component("Safe Area Decal"))
    ring = _ring(ef)
    assert ring["color"].value == safe["color"].value
    assert ring["materials"] == safe["materials"] and ring["mesh"] == safe["mesh"]
