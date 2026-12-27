"""A mod status's effects and look on the body: the chain `rsmm apply` adds to
Character_Common (engine.status_fx)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from rsmm.engine import corpus, named_id
from rsmm.engine import entity_fields as EF
from rsmm.engine import entity_graph as EG
from rsmm.engine import status_fx as SF
from rsmm.engine import status_table as ST
from rsmm.engine._stat_keys_gen import STAT_KEYS
from rsmm.sdk.content import ContentDef, ContentError
from rsmm.sdk.kinds import statuses as SK

FX = "Settings\\FX\\Common_FX\\Bleed_Burst.vfx.ot"


def _raw():
    return corpus.read(SF.DECODED)


needs_corpus = pytest.mark.skipif(_raw() is None, reason="Ravenswatch is not installed")


def _row(mod_id, name, **f):
    return SK.records(mod_id, {"name": name, "look": "debuff", **f})[1]


def _mod(tmp_path, mod_id, rows, enabled=True):
    root = tmp_path / mod_id
    stage = root / "assets" / ST.STAGING
    stage.mkdir(parents=True)
    (stage / ST.ROWS_FILE).write_text(json.dumps(rows), encoding="utf-8")
    return SimpleNamespace(id=mod_id, enabled=enabled, assets_dir=root / "assets")


def _fields(c):
    return {f.name: f for f in EF.fields(c)}


@needs_corpus
def test_a_status_with_effects_and_fx_gets_its_chain():
    raw = _raw()
    row = _row("m", "Hunted", effects=["Weak", "Increase damage taken"], fx=FX)
    out = SF.patch(raw, [("m", row)])
    sid = named_id.of("m:Hunted")
    parts = {c.name: c for c in EG.parse(out).components if c.group == "Status Hunted"}
    pre = f"Status {sid:08x}"
    assert set(parts) == {f"{pre} Listener", f"{pre} State", f"{pre} Effect 1",
                          f"{pre} Effect 2", f"{pre} Fx"}
    listener = _fields(parts[f"{pre} Listener"])
    assert int.from_bytes(bytes.fromhex(listener["bytes_3"].text.replace(" ", "")),
                          "little") == sid
    assert listener["ref_6"].text.endswith(f"\\{pre} State")
    state = _fields(parts[f"{pre} State"])
    held = sorted(i.text.rsplit("\\", 1)[1] for i in state["while_active"].items)
    assert held == [f"{pre} Effect 1", f"{pre} Effect 2", f"{pre} Fx"]
    assert not state["activates"].items             # Merlin's zone sounds dropped
    assert not state["on_exit_activate"].items
    for n, stat in ((1, "Weak"), (2, "Increase damage taken")):
        mod = _fields(parts[f"{pre} Effect {n}"])
        assert int(mod["modifier_id"].text.split()[-1]) == STAT_KEYS[stat]
        assert mod["amount"].text.endswith(f"\\{pre} Listener")   # the status's value
    assert out.count(FX.encode()) == raw.count(FX.encode()) + 1
    # the template chain is untouched
    old = {c.name: bytes(c.body) for c in EG.parse(raw).components}
    new = {c.name: bytes(c.body) for c in EG.parse(out).components}
    assert all(new[n] == old[n] for n in (SF.LISTENER, SF.STATE, SF.MODIFIER, SF.FX))


@needs_corpus
def test_fx_only_and_effects_only_drop_the_other_part():
    raw = _raw()
    out = SF.patch(raw, [("m", _row("m", "Glow", fx=FX)),
                         ("m", _row("m", "Sap", effects=["Weak"]))])
    states = {c.group: _fields(c) for c in EG.parse(out).components
              if c.name.endswith(" State") and c.group in ("Status Glow", "Status Sap")}
    held = {g: [i.text.rsplit(" ", 1)[1] for i in f["while_active"].items]
            for g, f in states.items()}
    assert held == {"Status Glow": ["Fx"], "Status Sap": ["1"]}


@needs_corpus
def test_apply_adds_the_chains_and_disabling_restores_vanilla(tmp_path):
    original = _raw()
    entity = tmp_path / "game" / "cc.gen"
    entity.parent.mkdir()
    entity.write_bytes(original)
    plain = _mod(tmp_path, "plain", [_row("plain", "Icon only")])
    fx = _mod(tmp_path, "fx", [_row("fx", "Hunted", effects=["Weak"])])

    assert SF.sync_status_fx(entity, False, [plain]) == 0       # nothing to add
    assert SF.sync_status_fx(entity, False, [plain, fx]) == 1
    assert entity.read_bytes() != original
    assert SF.sync_status_fx(entity, False, [plain, fx]) == 0   # idempotent
    fx.enabled = False
    assert SF.sync_status_fx(entity, False, [plain, fx]) == 1
    assert entity.read_bytes() == original
    assert not entity.with_name(entity.name + ".rsmm.bak").exists()


@pytest.mark.parametrize("fields, needle", [
    ({"effects": ["Not A Stat"]}, "no stat named"),
    ({"effects": "Weak"}, "list of stat names"),
    ({"effects": ["Weak", "Weak"]}, "twice"),
    ({"fx": "HUD\\x.png"}, "vfx.ot"),
])
def test_bad_effect_fields_are_refused(tmp_path, fields, needle):
    with pytest.raises(ContentError, match=needle):
        SK.emit("m", ContentDef("status", "X", {"look": "debuff", **fields}), tmp_path)
