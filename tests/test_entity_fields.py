"""Readable names for positional entity fields (#628)."""

from __future__ import annotations

import re

import pytest

from rsmm.engine import corpus
from rsmm.engine import entity_fields as EF
from rsmm.engine import entity_graph as EG
from rsmm.engine import entity_graph_edit as EE

RED = "EntitySettings/Heroes/Hero_Red/Hero_Red.entity.ot.EntitySettingsResource.gen"
_POSITIONAL = re.compile(r"^(value|ref|bytes|obj)_\d+$")


def test_each_alias_names_one_positional_field_and_looks_like_none():
    for cls, names in EF.ALIASES.items():
        assert len(set(names.values())) == len(names), cls
        for alias, pos in names.items():
            assert _POSITIONAL.match(pos), (cls, pos)
            assert not _POSITIONAL.match(alias), (cls, alias)
            assert EF.canonical(cls, alias) == pos
            assert EF.canonical(cls, f"{alias}[2]") == f"{pos}[2]"
            assert EF.readable(cls, pos) == alias
    assert EF.canonical("oCEntityCpntTimerSettings", "value_28") == "value_28"


@pytest.mark.slow
@pytest.mark.skipif(corpus.read(RED) is None, reason="no hero corpus")
def test_every_alias_is_a_field_of_its_kind_on_every_shipped_part():
    seen: dict[str, int] = {}
    for rel in corpus.rels():
        if not rel.endswith(".entity.ot.EntitySettingsResource.gen"):
            continue
        try:
            g = EG.parse(corpus.read(rel))
        except Exception:     # noqa: BLE001 - files the parser declines are not ours to judge
            continue
        for c in g.components:
            names = EF.ALIASES.get(c.cls)
            if not names:
                continue
            seen[c.cls] = seen.get(c.cls, 0) + 1
            kinds = {f.name: f.kind for f in EF.fields(c)}
            for alias, pos in names.items():
                assert kinds.get(pos) == pos.rsplit("_", 1)[0], (rel, c.name, alias, pos)
    assert set(seen) == set(EF.ALIASES)


@pytest.mark.skipif(corpus.read(RED) is None, reason="no hero corpus")
def test_an_edit_reads_and_writes_a_field_by_either_name():
    ef = EE.EntityFile(corpus.read(RED), "Hero_Red")
    ctl = "Primary Ability Controller"
    assert ef.get_value(ctl, "cooldown") == ef.get_value(ctl, "value_4")
    ef.set_value(ctl, "cooldown", 7.5)
    assert ef.get_value(ctl, "value_4") == 7.5
    with pytest.raises(EE.EntityEditError, match=r"cooldown \(value_4\)"):
        ef.set_value(ctl, "cooldwn", 1.0)


def test_lint_suggests_the_names_the_last_apply_noted(tmp_path, capsys):
    import json

    from rsmm.cli import lint
    assert lint._lint_field_names(tmp_path) == 0          # never applied: quiet
    (tmp_path / ".rsmm_fields.json").write_text(json.dumps(
        ["Bleed Damage.value_28 -> damage"]), encoding="utf-8")
    assert lint._lint_field_names(tmp_path) == 1
    assert "Bleed Damage.value_28 -> damage" in capsys.readouterr().out


def test_corrected_aliases_keep_their_former_names():
    """Aliases the controller's field order corrected still resolve."""
    cls = "oCDtEntityCpntAbilityControllerSettings"
    for old, new, pos in (("has_cooldown?", "has_cooldown", "value_16"),
                          ("snap_direction?", "snap_direction", "value_10"),
                          ("alternate_input", "use_alternate_input", "value_21")):
        assert EF.canonical(cls, old) == EF.canonical(cls, new) == pos
        assert EF.readable(cls, pos) == new


def test_the_damage_records_former_names_still_resolve():
    """Three damage aliases moved to the names of the fields' meaning; the
    former names keep building."""
    cls = "oCDtEntityCpntDamageSettings"
    for old, new, pos in (("base_damage", "flat_damage", "value_2"),
                          ("damage", "damage_multiplier", "value_28"),
                          ("on_kill", "on_character_killed", "ref_33")):
        assert EF.canonical(cls, old) == EF.canonical(cls, new) == pos
        assert EF.readable(cls, pos) == new
    assert EF.canonical(cls, "on_kill_or_destroy") == "ref_14"
