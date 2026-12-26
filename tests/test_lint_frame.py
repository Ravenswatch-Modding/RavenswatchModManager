"""`rsmm lint` checks a frame hero's table without building it."""
from rsmm.cli import lint


def _hero(**frame):
    return [{"kind": "hero", "id": "H", "frame": frame}]


def test_an_unknown_frame_key_and_a_bad_template_key_are_errors(capsys):
    errs, _ = lint._lint_frame("m", _hero(rigg="x", abilities={"power": {
        "template": "Piper: Secondary", "omti": ["vfx"]}}))
    out = capsys.readouterr().out
    assert errs == 2 and "frame has no rigg" in out and "not omti" in out


def test_a_clean_frame_passes_and_a_plain_button_may_have_other_keys(capsys):
    assert lint._lint_frame("m", _hero(rig="Hero_Kintaro", abilities={
        "special": {"name": "Whirl", "hits": []}})) == (0, 0)


def test_an_unplayed_feature_warns(capsys):
    _, warns = lint._lint_frame("m", _hero(edits=[{"lend": "X", "from": "Piper"}]))
    assert warns == 1 and "built but not seen in game" in capsys.readouterr().out


def test_frame_hits_walks_stars_and_lists():
    node = {"frame": {"abilities": {"a": {"omit": 1}, "b": {}}, "edits": [{"lend": 1}, {}]}}
    assert list(lint._frame_hits(node, "frame.abilities.*.omit".split("."))) == [1]
    assert list(lint._frame_hits(node, "frame.edits[].lend".split("."))) == [1]
    assert list(lint._frame_hits(node, "frame.nope".split("."))) == []


def test_a_template_button_takes_the_keys_the_kind_reads_first(capsys):
    """name, description and steps are taken off a button before the template
    parser sees it, so lint must not refuse them (the build accepts them)."""
    assert lint._lint_frame("m", _hero(rig="Hero_Kintaro", abilities={"power": {
        "template": "Red: Wolf Primary", "name": "Howl", "description": "A howl.",
        "steps": [{"summon": "x"}]}})) == (0, 0)


def test_a_feature_played_and_broken_warns_that_it_does_not_work(capsys):
    """The cooked frame.resources gauge was played and draws nothing (#608):
    lint says so instead of calling it merely untested."""
    _, warns = lint._lint_frame("m", _hero(resources={"Rage": {"max": 100}}))
    out = capsys.readouterr().out
    assert warns == 1 and "does not work yet" in out and "#608" in out
    assert "built but not seen" not in out
