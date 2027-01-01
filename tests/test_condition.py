"""The talent and editor share the same checks for a bonus's `when` table."""

import pytest

from rsmm.engine import condition
from rsmm.engine import talent_quest as TQ
from rsmm.sdk.content import ContentError
from rsmm.sdk.kinds.talents import _coerce_add_stats


def test_during_normalises_the_button_and_keeps_the_part_label():
    parsed = condition.parse({"during": "pOwEr"})
    assert parsed == {"during": "POWER"}
    assert condition.label(parsed) == " During POWER"


@pytest.mark.parametrize("raw", [None, [], "POWER", {}])
def test_when_needs_a_nonempty_table(raw):
    with pytest.raises(condition.ConditionError, match="when.*non-empty table.*during"):
        condition.parse(raw)


def test_unknown_key_names_the_key_and_the_choices():
    with pytest.raises(condition.ConditionError, match="druing.*during"):
        condition.parse({"during": "POWER", "druing": "POWER"})


@pytest.mark.parametrize("button", [1, None, [], "", "JUMP"])
def test_during_needs_a_button(button):
    with pytest.raises(condition.ConditionError, match="when.during.*unknown ability.*POWER"):
        condition.parse({"during": button})


def test_the_talent_kind_refuses_a_non_table_when():
    with pytest.raises(ContentError, match="when must be a table"):
        _coerce_add_stats({"talent": "Trait Fire", "stat": "Attack power", "values": 0.3,
                           "when": "POWER"})


def test_quest_rewards_refuse_when():
    reward = {"add_stats": [{"stat": "Attack power", "values": 0.3,
                             "when": {"during": "POWER"}}]}
    with pytest.raises(TQ.QuestError, match="always on.*no when"):
        TQ.parse_quest({"count": "kill", "times": 5, "reward": reward}, "quest")


@pytest.mark.parametrize(("per_step", "message"), [
    ([{"stat": "Attack power", "values": 0.01, "when": {"during": "POWER"}}], "stays on.*no when"),
    ([{"stat": "Invulnerable", "values": 1}], "held only for a while"),
    ([{"values": 1}], "each is"),
    ({"stat": "Attack power", "values": 0.01}, "is a list"),
])
def test_quest_per_step_takes_plain_stats(per_step, message):
    with pytest.raises(TQ.QuestError, match=f"quest.per_step.*{message}"):
        TQ.parse_quest({"count": "kill", "times": 5, "per_step": per_step}, "quest")


def test_stance_needs_a_name():
    assert condition.label(condition.parse({"stance": "Ice"})) == " In Ice"
    with pytest.raises(condition.ConditionError, match="when.stance"):
        condition.parse({"stance": ""})
