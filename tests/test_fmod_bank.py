"""FMOD bank rebuild (rsmm.engine.fmod_bank) and the `sound` kind.

Offline tests use synthetic FSB5 / RIFF data; the rest need an install and
skip without one."""

from __future__ import annotations

import struct

import pytest

from rsmm.engine import fmod_bank as F


def _fsb(sizes: list[int]) -> bytes:
    subs = [(F.Subsound(i, f"s{i}", 48000, 1, 100 * (i + 1), 0, 0,
                        [(F.CHUNK_VORBIS, struct.pack("<II", 7, 0))]),
             bytes([i + 1]) * n) for i, n in enumerate(sizes)]
    return F.fsb5_build(subs)


def _bank(fsbs: list[bytes]) -> bytes:
    """Minimal RIFF FEV bank: FMT, LIST PROJ with SNDH, then SND chunks.
    SNDH carries the sizes only; bank_replace_fsb({}) fills in the offsets
    and aligns the data."""
    sndh = struct.pack("<HH", 2 * len(fsbs) + 1, 8) + b"".join(
        struct.pack("<II", 0, len(f)) for f in fsbs)
    proj = b"PROJ" + b"SNDH" + struct.pack("<I", len(sndh)) + sndh
    out = (b"RIFF\0\0\0\0FEV " + b"FMT " + struct.pack("<III", 8, 142, 140)
           + b"LIST" + struct.pack("<I", len(proj)) + proj)
    for f in fsbs:
        out += b"SND " + struct.pack("<I", len(f)) + f
    out = out[:4] + struct.pack("<I", len(out) - 8) + out[8:]
    return F.bank_replace_fsb(out, {})


def test_fsb5_build_parse_round_trip():
    fsb = _fsb([5, 40, 33])
    subs = F.fsb5_subsounds(fsb)
    assert [s.name for s, _ in subs] == ["s0", "s1", "s2"]
    assert [d.rstrip(b"\0") for _, d in subs] == [b"\1" * 5, b"\2" * 40, b"\3" * 33]
    assert all(s.offset % 32 == 0 for s, _ in subs)
    assert F.fsb5_build(subs, fsb[:60]) == fsb


def test_fsb5_replace_keeps_name_and_count():
    out = F.fsb5_subsounds(F.fsb5_replace(_fsb([5, 40]), {0: _fsb([70])}))
    assert [s.name for s, _ in out] == ["s0", "s1"]
    assert out[0][1].rstrip(b"\0") == b"\1" * 70


def test_bank_replace_updates_sndh_and_alignment():
    bank = _bank([_fsb([5]), _fsb([9, 9])])
    new = _fsb([300])
    out = F.bank_replace_fsb(bank, {0: new})
    assert F.bank_fsb(out, 0) == new
    assert F.bank_fsb(out, 1) == F.bank_fsb(bank, 1)
    assert all(off % 32 == 0 for off, _ in F.parse_bank(F.bank_head(out)).tables)
    assert struct.unpack_from("<I", out, 4)[0] == len(out) - 8
    assert F.bank_replace_fsb(out, {}) == out


def test_ogg_crc_matches_bitwise_reference():
    data = b"OggS\0\2" + bytes(range(40))
    crc = 0
    for b in data:
        crc ^= b << 24
        for _ in range(8):
            crc = ((crc << 1) ^ 0x04C11DB7 if crc & 0x80000000 else crc << 1) & 0xFFFFFFFF
    assert F.ogg_crc(data) == crc


def test_not_a_bank():
    with pytest.raises(F.FmodBankError):
        F.parse_bank(b"nope" * 4)
    with pytest.raises(F.FmodBankError):
        F.parse_fsb5(b"nope")


# --------------------------------------------------------------------------
# against the installed game

def _need_game():
    try:
        return F.setup_headers(), F.read_bank("Hero_Piper")
    except F.FmodBankError:
        pytest.skip("no Ravenswatch install")


def test_game_sounds_round_trip_byte_for_byte():
    setups, bank = _need_game()
    fsb = F.bank_fsb(bank, 0)
    for s, d in F.fsb5_subsounds(fsb)[:40]:
        ogg = F.subsound_to_ogg(s, d, setups)
        peak = struct.unpack("<f", s.chunk(F.CHUNK_PEAK))[0]
        assert F.fsb5_replace(fsb, {s.index: F.ogg_to_fsb5(ogg, setups, peak=peak)}) == fsb
    assert F.bank_replace_fsb(bank, {0: fsb}) == bank


def test_event_resolves_to_its_variants():
    _need_game()
    refs = F.event_sounds(F.guid_of("event:/Heroes/Piper/Voice/HP_Whistle_LaunchRats"))
    assert len(refs) > 1 and {r.bank for r in refs} == {"Hero_Piper"}


def test_sound_kind_stacks_two_blocks_on_one_bank(tmp_path):
    setups, bank = _need_game()
    from rsmm.sdk.content import ContentDef, ContentRegistry

    orig = F.fsb5_subsounds(F.bank_fsb(bank, 0))
    s, d = orig[0]
    (tmp_path / "sounds").mkdir()
    (tmp_path / "sounds" / "x.ogg").write_bytes(F.subsound_to_ogg(s, d, setups))
    a = "event:/Heroes/Piper/Voice/HP_Whistle_LaunchRats"
    b = "event:/Heroes/Piper/Abilities/BasicAttack/HP_BasicAttack_Flute"
    reg = ContentRegistry("t")
    reg.defs.append(ContentDef("sound", "a", {"sounds": {a: "sounds/x.ogg"}}))
    reg.defs.append(ContentDef("sound", "b", {"sounds": {b: "sounds/x.ogg"}}))
    built = reg.emit(tmp_path / "assets")[-1].read_bytes()
    new = F.fsb5_subsounds(F.bank_fsb(built, 0))
    changed = {r.index for e in (a, b) for r in F.event_sounds(F.guid_of(e))}
    assert changed
    for i, ((o, od), (n, nd)) in enumerate(zip(orig, new, strict=True)):
        assert n.name == o.name
        assert (nd == od) == (i not in changed or od == d)


def test_sound_kind_rejects_an_unknown_event(tmp_path):
    _need_game()
    from rsmm.sdk.content import ContentDef, ContentError, ContentRegistry

    reg = ContentRegistry("t")
    reg.defs.append(ContentDef("sound", "a", {"sounds": {"event:/nope": "x.ogg"}}))
    with pytest.raises(ContentError, match="not a game event"):
        reg.emit(tmp_path / "assets")


def _master_plays(bank: bytes) -> dict:
    m = F.parse_bank(F.bank_head(bank))
    ix = {g: [F.NEW_SOUND_BANK] for g in m.events}
    return m, {g: F.event_sounds(g, model=lambda _n: m, index=ix) for g in m.events}


def test_every_slot_takes_a_new_sound_and_leaves_other_events_alone():
    setups, piper = _need_game()
    s, d = F.fsb5_subsounds(F.bank_fsb(piper, 0))[0]
    one = F.ogg_to_fsb5(F.subsound_to_ogg(s, d, setups), setups, name="rsmm_new")
    bank = F.read_bank(F.NEW_SOUND_BANK)
    bm, before = _master_plays(bank)
    nested = {F._starts(bm, i) for i in bm.instruments.values()} - {None}
    count = len(F.fsb5_subsounds(F.bank_fsb(bank, 0)))
    for path in F.NEW_SOUND_SLOTS:
        g = F.guid_of(path)
        assert F.event_index()[g] == [F.NEW_SOUND_BANK] and not F.plan_slot(bm, g).blocker
        out, i = F.bank_add_sound_event(bank, g, one)
        assert i == count
        _, after = _master_plays(out)
        assert after[g] and {r.index for r in after[g]} == {i}
        roots = [e for e in bm.events if e not in nested and e != g]
        others = set(roots) | {n for r in roots for n in F._reach(bm, r)[1]}
        assert all(after[e] == before[e] for e in others), path
        assert F.bank_add_sound_event(out, g, one) == (out, i)   # again: in place, stable


def test_sound_kind_adds_two_new_sounds(tmp_path):
    setups, piper = _need_game()
    from rsmm.sdk.content import ContentDef, ContentRegistry

    s, d = F.fsb5_subsounds(F.bank_fsb(piper, 0))[0]
    (tmp_path / "sounds").mkdir()
    (tmp_path / "sounds" / "x.ogg").write_bytes(F.subsound_to_ogg(s, d, setups))
    a, b = F.NEW_SOUND_SLOTS[:2]
    reg = ContentRegistry("t")
    reg.defs.append(ContentDef("sound", "a", {"adds": {a: "sounds/x.ogg"}}))
    reg.defs.append(ContentDef("sound", "b", {"adds": {b.upper(): "sounds/x.ogg"}}))
    built = reg.emit(tmp_path / "assets")[-1].read_bytes()
    _, plays = _master_plays(built)
    n = len(F.fsb5_subsounds(F.bank_fsb(F.read_bank(F.NEW_SOUND_BANK), 0)))
    assert {r.index for r in plays[F.guid_of(a)]} == {n}
    assert {r.index for r in plays[F.guid_of(b)]} == {n + 1}


def test_sound_kind_rejects_a_busy_event_as_a_slot(tmp_path):
    _need_game()
    from rsmm.sdk.content import ContentDef, ContentError, ContentRegistry

    reg = ContentRegistry("t")
    reg.defs.append(ContentDef("sound", "a", {
        "adds": {"event:/GUI/MainBook/GUI_Generic_Validate": "x.ogg"}}))
    with pytest.raises(ContentError, match="not a free slot"):
        reg.emit(tmp_path / "assets")
