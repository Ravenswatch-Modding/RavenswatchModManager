"""Records the game drops while their content is not loaded come back: items
out of the catalog, and a disabled mod's hero with its talents (#549).

Synthetic profiles only (see test_save_editor): RSMM_GAME_DIR / RSMM_DATA_DIR
point at temp dirs, never a real `_Save`.
"""

from __future__ import annotations

import pytest
from test_save_editor import G1, G2, SK, H, _full

from rsmm.engine import profile_data as PD
from rsmm.engine import save_ledger as L
from rsmm.engine import savefile as SF
from rsmm.engine.paths import COOKING_REL


@pytest.fixture
def game(tmp_path, monkeypatch):
    g = tmp_path / "game"
    (g / COOKING_REL).mkdir(parents=True)
    (g / "_Save").mkdir()
    monkeypatch.setenv("RSMM_GAME_DIR", str(g))
    monkeypatch.setenv("RSMM_DATA_DIR", str(tmp_path / "data"))
    (g / "_Save" / "Profile_1.ob").write_bytes(_full())
    return g


def _items(p) -> dict[bytes, SF.ItemRecord]:
    return {r.guid: r for r in SF.item_records(SF.load(p))}


def _lose(p, guid: bytes) -> None:
    """What a session without `guid` in the catalog leaves: no record for it.
    (Re-keyed in place rather than cut out: the save has no remove primitive,
    and for the ledger a record under another GUID is the same as none.)"""
    s = SF.load(p)
    at = bytes(s.data).find(guid)
    s.data[at:at + 16] = bytes(16)
    SF.write(s, backup=False)
    assert guid not in _items(p)


def test_append_keeps_every_other_byte_and_still_decodes(tmp_path):
    p = tmp_path / "Profile_1.ob"
    p.write_bytes(_full())
    s = SF.load(p)
    before, old = PD.parse(s), bytes(s.data)
    new = bytes(range(100, 116))
    SF.append_item_records(s, [new + bytes(12)])
    SF.write(s, backup=False)
    after = PD.parse(SF.load(p))
    assert len(after.objects) == len(before.objects) + 1
    assert after.root_refs == [*before.root_refs, len(before.objects)]
    assert after.objects[-1].cls == SF.ITEM_CLASS and new in _items(p)
    assert all(old[a.start:a.end] == bytes(after.save.data[b.start:b.end])
               for a, b in zip(before.objects, after.objects, strict=False))
    assert old[before.player.start:before.run.end] == \
        bytes(after.save.data[after.player.start:after.run.end])


def test_a_dropped_record_comes_back_with_its_progress(game):
    save = game / "_Save" / "Profile_1.ob"
    had = _items(save)[G1]
    assert L.sync(game) == 0                   # apply with the ban: remembered
    _lose(save, G1)                            # the banned session's save
    assert L.sync(game) == 1                   # restore: put back
    back = _items(save)[G1]
    assert SF.item_body(back) == SF.item_body(had)
    assert G2 in _items(save)
    PD.parse(SF.load(save))
    assert L.sync(game) == 0                   # nothing left to do


def test_the_temp_profile_is_repaired_too(game):
    save, temp = game / "_Save" / "Profile_1.ob", game / "_Save" / "Profile_1_Temp.ob"
    temp.write_bytes(save.read_bytes())
    L.sync(game)
    _lose(save, G1)
    _lose(temp, G1)
    assert L.sync(game) == 2
    assert G1 in _items(save) and G1 in _items(temp)


def test_dry_run_writes_nothing(game):
    save = game / "_Save" / "Profile_1.ob"
    L.sync(game)
    _lose(save, G1)
    before = save.read_bytes()
    assert L.sync(game, dry_run=True) == 1
    assert save.read_bytes() == before


def test_an_unreadable_save_is_left_alone(game):
    save = game / "_Save" / "Profile_1.ob"
    save.write_bytes(b"not a save at all, but long enough")
    assert L.sync(game) == 0
    assert save.read_bytes() == b"not a save at all, but long enough"


def test_a_dropped_hero_comes_back_with_its_rank(game):
    save = game / "_Save" / "Profile_1.ob"
    L.sync(game)                               # apply with the hero mod still on
    _lose(save, H)                             # a session without the hero
    assert L.sync(game) == 1
    p = PD.parse(SF.load(save))
    hero = next(o for o in p.objects if o.fields.get("guid") and o.get("guid") == H.hex())
    assert hero.get("level") == 2.5 and PD.lock_state(hero.children["lock"]) == "unlocked"
    assert p.objects.index(hero) in p.root_refs


def test_a_talent_comes_back_with_its_own_unlock_condition(game):
    save = game / "_Save" / "Profile_1.ob"
    L.sync(game)
    _lose(save, SK)
    n = len(PD.parse(SF.load(save)).objects)
    assert L.sync(game) == 1
    p = PD.parse(SF.load(save))
    assert len(p.objects) == n + 2             # the talent and the condition its lock names
    sk = p.objects[-1]
    assert sk.get("guid") == SK.hex() and len(p.objects) - 1 in p.root_refs
    (cond,) = sk.children["lock"].get("conditions")
    assert cond == n and cond not in p.root_refs
    assert p.objects[cond].cls == "HeroRankGameLockConditionData"
    assert L.sync(game) == 0


def test_the_old_item_ledger_seeds_the_new_one(game, tmp_path):
    import json
    save = game / "_Save" / "Profile_1.ob"
    body = SF.item_body(_items(save)[G1]).hex()
    (tmp_path / "data").mkdir(exist_ok=True)
    (tmp_path / "data" / L.OLD_LEDGER_NAME).write_text(json.dumps({"Profile_1": {G1.hex(): body}}))
    _lose(save, G1)                            # lost before the new ledger existed
    assert L.sync(game) == 1
    assert SF.item_body(_items(save)[G1]).hex() == body


def _hero(p: PD.Profile) -> PD.Node:
    return next(o for o in p.objects if o.cls == "oCDtHeroProfileData" and o.get("guid") == H.hex())


def test_a_deleted_then_reinstalled_hero_mod_gets_its_latest_rank_back(game):
    save = game / "_Save" / "Profile_1.ob"
    L.sync(game)                               # apply that installed the hero mod
    s = SF.load(save)                          # play: the hero ranks up
    PD.set_hero_level(s, _hero(PD.parse(s)), 5.0)
    SF.resign(s)
    SF.write(s, backup=False)
    L.sync(game)                               # apply after deleting the mod: records rank 5
    _lose(save, H)                             # a session without the hero
    assert L.sync(game) == 1                   # any apply meanwhile puts it back...
    _lose(save, H)                             # ...and the next session drops it again
    assert L.sync(game) == 1                   # apply after reinstalling the mod
    assert _hero(PD.parse(SF.load(save))).get("level") == 5.0
    assert L.sync(game) == 0


def test_a_reinstalled_hero_gets_the_same_guid():
    """The ledger matches records by GUID, so a reinstall only finds its old
    progress if a hero's GUID depends on nothing but its mod id and hero id."""
    from rsmm.engine import hero_cook
    assert hero_cook.alias_guid("mod", "hero") == hero_cook.alias_guid("mod", "hero")
    assert hero_cook.alias_guid("mod", "hero") != hero_cook.alias_guid("mod2", "hero")
