import pytest

from hunter_system.domain import attributes as attrs
from hunter_system.domain import ranks


def test_display_value_formula() -> None:
    assert attrs.display_value(0) == 10
    assert attrs.display_value(3) == 11
    assert attrs.display_value(100) == 20
    assert attrs.display_value(400) == 30
    assert attrs.display_value(-5) == 10  # nunca abaixo da base


def test_intelligence_is_average_of_knowledge_and_logic() -> None:
    values = attrs.attribute_values({"knowledge": 100, "logic": 0})
    assert values["knowledge"] == 20 and values["logic"] == 10
    assert values["intelligence"] == 15
    assert set(values) == {a.code for a in attrs.ATTRIBUTES}


def test_attribute_map_validation() -> None:
    attrs.validate_attribute_map({"knowledge": 1, "logic": 2})
    with pytest.raises(ValueError):
        attrs.validate_attribute_map({"intelligence": 1})  # derivado
    with pytest.raises(ValueError):
        attrs.validate_attribute_map({"knowledge": 1, "logic": 1, "technical": 1})  # mais de 2
    with pytest.raises(ValueError):
        attrs.validate_attribute_map({"knowledge": 0})


def test_rank_e_requires_awakening() -> None:
    assert not ranks.evaluate("E", ranks.RankFacts()).all_met
    assert ranks.evaluate("E", ranks.RankFacts(awakened=True)).all_met


def test_rank_d_criteria_are_available_in_phase_3() -> None:
    ev = ranks.evaluate("D", ranks.RankFacts(awakened=True, disciplines_level5=99))
    assert not ev.all_met and not ev.blocked_by_future_phase
    met = ranks.evaluate("D", ranks.RankFacts(skills_unlocked_ev2=5, projects_or_labs=1))
    assert met.all_met


def test_rank_c_needs_a_dungeon_in_phase_4() -> None:
    ev = ranks.evaluate("C", ranks.RankFacts(disciplines_level5=9, skills_mastered_ev3=9, dungeons_completed=0))
    assert not ev.blocked_by_future_phase and not ev.all_met
    ev = ranks.evaluate("C", ranks.RankFacts(disciplines_level5=9, skills_mastered_ev3=9, dungeons_completed=1))
    assert ev.all_met


def test_rank_c_discipline_criterion_is_available_now() -> None:
    ev = ranks.evaluate("C", ranks.RankFacts(disciplines_level5=2))
    disciplines = next(c for c in ev.criteria if c.definition.key == "disciplines")
    assert disciplines.available and disciplines.met
    assert not ev.all_met


def test_undefined_ranks_are_never_met() -> None:
    for r in ("A", "S"):
        ev = ranks.evaluate(r, ranks.RankFacts())
        assert not ev.defined and not ev.all_met


def test_next_rank_order() -> None:
    assert ranks.next_rank(None) == "E"
    assert ranks.next_rank("E") == "D"
    assert ranks.next_rank("S") is None
    with pytest.raises(ValueError):
        ranks.evaluate("Z", ranks.RankFacts())
