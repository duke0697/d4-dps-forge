import pytest

from damage_engine.classes import get_class
from damage_engine.formulas import (
    additive_for_branch, base_damage, globals_for_branch, main_stat_multiplier,
)
from damage_engine.types import (
    AdditiveCondition, Affix, GlobalMultiplier, Weapon,
)


def test_base_damage_uses_average():
    w = Weapon(min_damage=100, max_damage=300)
    assert base_damage(w, 1.0) == 200
    assert base_damage(w, 1.5) == 300


def test_main_stat_multiplier_zero_returns_one():
    meta = get_class("barbarian")
    assert main_stat_multiplier(meta, 0) == 1.0


def test_main_stat_multiplier_scales_linearly():
    meta = get_class("barbarian")  # coef 0.001
    assert main_stat_multiplier(meta, 1000) == pytest.approx(2.0)


def test_additive_always_included_in_all_branches():
    a = (Affix("X", 0.5, AdditiveCondition.ALWAYS),)
    for c in (False, True):
        for v in (False, True):
            for o in (False, True):
                assert additive_for_branch(a, is_crit=c, is_vuln=v, is_op=o) == 0.5


def test_additive_on_crit_only_in_crit_branch():
    a = (Affix("CritDmg", 0.6, AdditiveCondition.ON_CRIT),)
    assert additive_for_branch(a, is_crit=True, is_vuln=False, is_op=False) == 0.6
    assert additive_for_branch(a, is_crit=False, is_vuln=False, is_op=False) == 0.0


def test_additive_on_vulnerable_only_in_vuln_branch():
    a = (Affix("VulnDmg", 0.4, AdditiveCondition.ON_VULNERABLE),)
    assert additive_for_branch(a, is_crit=False, is_vuln=True, is_op=False) == 0.4
    assert additive_for_branch(a, is_crit=False, is_vuln=False, is_op=False) == 0.0


def test_additive_on_overpower_only_in_op_branch():
    a = (Affix("OPDmg", 0.3, AdditiveCondition.ON_OVERPOWER),)
    assert additive_for_branch(a, is_crit=False, is_vuln=False, is_op=True) == 0.3
    assert additive_for_branch(a, is_crit=False, is_vuln=False, is_op=False) == 0.0


def test_additive_sums_multiple_always():
    a = (
        Affix("A", 0.10),
        Affix("B", 0.20),
        Affix("C", 0.30),
    )
    assert additive_for_branch(a, is_crit=False, is_vuln=False, is_op=False) == pytest.approx(0.60)


def test_globals_unconditional_always_apply():
    g = (GlobalMultiplier("Aspect", 0.30),)
    assert globals_for_branch(g, is_crit=False, is_vuln=False, is_op=False) == 1.30


def test_globals_conditional_skip_when_false():
    g = (GlobalMultiplier("OnVuln", 0.50, requires_vulnerable=True),)
    assert globals_for_branch(g, is_crit=False, is_vuln=False, is_op=False) == 1.0
    assert globals_for_branch(g, is_crit=False, is_vuln=True, is_op=False) == 1.5


def test_globals_multiply_independently():
    g = (
        GlobalMultiplier("A", 0.30),
        GlobalMultiplier("B", 0.50),
    )
    assert globals_for_branch(g, is_crit=False, is_vuln=False, is_op=False) == pytest.approx(1.30 * 1.50)
