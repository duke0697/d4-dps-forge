import pytest

from damage_engine.overpower import (
    overpower_additive_bonus, overpower_x_multiplier,
)
from damage_engine.types import OverpowerInputs


def test_x_mult_at_full_life():
    assert overpower_x_multiplier(1.0) == 1.5


def test_x_mult_at_half_life():
    assert overpower_x_multiplier(0.5) == 1.25


def test_x_mult_at_zero_life():
    assert overpower_x_multiplier(0.0) == 1.0


def test_additive_zero_when_base_life_zero():
    op = OverpowerInputs(max_life=10000, base_life=0)
    assert overpower_additive_bonus(op) == 0.0


def test_additive_zero_when_no_bonus_life_no_fortify():
    op = OverpowerInputs(max_life=9000, base_life=9000, current_fortify=0)
    assert overpower_additive_bonus(op) == 0.0


def test_additive_with_bonus_life_only():
    # MaxLife=18000, BaseLife=9000, Fortify=0
    # = (1+0) × (18000-9000)/9000 = 1.0
    op = OverpowerInputs(max_life=18000, base_life=9000, current_fortify=0)
    assert overpower_additive_bonus(op) == pytest.approx(1.0)


def test_additive_with_full_fortify_and_bonus_life():
    # Fortify=BaseLife → fortify_factor = 2; bonus_life_factor = 1
    op = OverpowerInputs(max_life=18000, base_life=9000, current_fortify=9000)
    assert overpower_additive_bonus(op) == pytest.approx(2.0)


def test_additive_handles_max_less_than_base():
    op = OverpowerInputs(max_life=5000, base_life=9000)
    assert overpower_additive_bonus(op) == 0.0  # clamped at zero
