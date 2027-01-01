"""The stored class and accessor tables are the installed game's.

A build writes these ids without opening a shipped file, so a game patch that
changes one must fail here. ``python scripts/gen_engine_ids.py`` writes the
tables again.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from rsmm.engine import _engine_ids_gen as IDS
from rsmm.engine import corpus
from rsmm.engine import entity_append as EA
from rsmm.engine import entity_parts as P

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/gen_engine_ids.py"
_spec = importlib.util.spec_from_file_location("gen_engine_ids", SCRIPT)
GEN = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(GEN)

needs_game = pytest.mark.skipif(
    not corpus.exists(f"EntitySettings/{GEN.SOURCES[0]}.entity.ot.EntitySettingsResource.gen"),
    reason="no game files")


@needs_game
@pytest.mark.slow
def test_the_class_table_is_the_games():
    assert GEN.classes() == IDS.CLASSES


@needs_game
def test_the_accessors_are_the_games():
    shipped = GEN.accessors()
    assert shipped == EA._shipped_accessors()
    # Which accessor wins a tie goes by the order they were read in.
    assert {k: list(c) for k, c in shipped.items()} == {
        k: list(c) for k, c in EA._shipped_accessors().items()}


def test_every_class_is_stored_with_its_parents():
    ids = {i for i, *_ in IDS.CLASSES.values()}
    assert len(ids) == len(IDS.CLASSES)
    assert {name for name, (*_, parent) in IDS.CLASSES.items() if parent not in ids} == {
        "oISerializable"}
    # Only Piper's file lists it.
    assert "oCDtEntityCpntContinuousAttackSettings" in IDS.CLASSES


def test_a_class_no_entity_uses_is_refused():
    with pytest.raises(P.PartError, match="no shipped entity uses oCNothing"):
        P.class_source("oCNothing")
