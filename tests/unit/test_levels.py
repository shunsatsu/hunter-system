import pytest

from hunter_system.domain.levels import DISCIPLINE_CURVE_V1, GENERAL_CURVE_V1, LevelCurve


@pytest.mark.parametrize(
    ("level", "xp"),
    [(1, 100), (2, 283), (3, 520), (4, 800), (9, 2700), (19, 8282)],
)
def test_general_curve_matches_approved_table(level: int, xp: int) -> None:
    assert GENERAL_CURVE_V1.xp_to_next(level) == xp


def test_cumulative_totals_from_proposal() -> None:
    assert GENERAL_CURVE_V1.total_for_level(2) == 100
    assert GENERAL_CURVE_V1.total_for_level(3) == 383
    assert GENERAL_CURVE_V1.total_for_level(5) == 1703
    assert 11_000 <= GENERAL_CURVE_V1.total_for_level(10) <= 11_200
    assert 67_000 <= GENERAL_CURVE_V1.total_for_level(20) <= 67_200


def test_discipline_curve_is_half() -> None:
    assert DISCIPLINE_CURVE_V1.xp_to_next(1) == 50
    assert DISCIPLINE_CURVE_V1.xp_to_next(4) == 400


def test_progress_boundaries() -> None:
    c = GENERAL_CURVE_V1
    assert c.progress(0).level == 1
    assert c.progress(99).level == 1
    p = c.progress(100)
    assert (p.level, p.xp_into_level, p.xp_for_next) == (2, 0, 283)
    assert c.progress(382).level == 2
    assert c.progress(383).level == 3
    assert c.progress(-50).level == 1  # nunca abaixo de 1


def test_progress_is_consistent_with_totals() -> None:
    c = GENERAL_CURVE_V1
    for level in range(1, 40):
        assert c.progress(c.total_for_level(level)).level == level
        assert c.progress(c.total_for_level(level) - 1).level == max(1, level - 1)


def test_fraction_and_remaining() -> None:
    p = GENERAL_CURVE_V1.progress(150)
    assert p.xp_into_level == 50
    assert p.xp_remaining == 233
    assert 0 < p.fraction < 1


def test_invalid_curve() -> None:
    with pytest.raises(ValueError):
        LevelCurve(0, 1.5)
    with pytest.raises(ValueError):
        GENERAL_CURVE_V1.xp_to_next(0)
