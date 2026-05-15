import pytest

from damage_engine import calculate
from damage_engine.types import (
    AdditiveCondition, Affix, DamageRequest, GlobalMultiplier,
    OverpowerInputs, SkillDamageKind, SkillInput,
)


def test_minimal_calculation_no_modifiers(minimal_request):
    r = calculate(minimal_request)
    # Base avg=5000, skill_pct=1.0, mainstat_mult=1.0, no add, no globals, no crit/vuln/op
    # Expected = 5000, DPS = 5000 * 1 * 1 = 5000
    assert r.expected_hit == 5000
    assert r.dps == 5000
    assert r.base_damage == 5000
    assert r.main_stat_multiplier == 1.0


def test_branch_probabilities_sum_to_one(minimal_request):
    req = DamageRequest(
        **{**minimal_request.__dict__,
           "crit_chance": 0.5, "vulnerable_uptime": 0.5, "overpower_chance": 0.5},
    )
    r = calculate(req)
    total_p = sum(b.probability for b in r.branches)
    assert total_p == pytest.approx(1.0)


def test_zero_crit_chance_yields_no_crit_branches(minimal_request):
    req = DamageRequest(**{**minimal_request.__dict__, "crit_chance": 0.0})
    r = calculate(req)
    for b in r.branches:
        assert b.crit is False


def test_full_crit_chance_yields_only_crit_branches(minimal_request):
    req = DamageRequest(**{**minimal_request.__dict__, "crit_chance": 1.0})
    r = calculate(req)
    for b in r.branches:
        assert b.crit is True


def test_dot_skips_crit_and_op_branches(barb_meta, basic_weapon):
    skill = SkillInput(name="Bleed", skill_percent=1.0, hits_per_second=1.0,
                       damage_kind=SkillDamageKind.DOT)
    req = DamageRequest(
        class_meta=barb_meta, main_stat=0, weapon=basic_weapon, skill=skill,
        crit_chance=0.5, overpower_chance=0.3,
    )
    r = calculate(req)
    for b in r.branches:
        assert b.crit is False
        assert b.overpower is False
    assert sum(b.probability for b in r.branches) == pytest.approx(1.0)


def test_channeled_skips_op_only(barb_meta, basic_weapon):
    skill = SkillInput(name="Beam", skill_percent=1.0, hits_per_second=4.0,
                       damage_kind=SkillDamageKind.CHANNELED)
    req = DamageRequest(
        class_meta=barb_meta, main_stat=0, weapon=basic_weapon, skill=skill,
        crit_chance=0.5, overpower_chance=0.3,
    )
    r = calculate(req)
    for b in r.branches:
        assert b.overpower is False
    has_crit = any(b.crit for b in r.branches)
    assert has_crit


def test_dps_includes_hps_and_attack_speed(minimal_request):
    req = DamageRequest(
        **{**minimal_request.__dict__, "attack_speed_multiplier": 1.5},
    )
    req2 = DamageRequest(
        **{**req.__dict__,
           "skill": SkillInput(req.skill.name, req.skill.skill_percent, 2.0)},
    )
    r = calculate(req2)
    # DPS = expected_hit * 2.0 (hps) * 1.5 (as)
    assert r.dps == pytest.approx(r.expected_hit * 2.0 * 1.5)


def test_crit_baseline_x150(barb_meta, basic_weapon, basic_skill):
    req = DamageRequest(
        class_meta=barb_meta, main_stat=0, weapon=basic_weapon, skill=basic_skill,
        crit_chance=1.0,
    )
    r = calculate(req)
    # 5000 × 1.5 = 7500
    assert r.expected_hit == pytest.approx(7500)


def test_vuln_baseline_x120(barb_meta, basic_weapon, basic_skill):
    req = DamageRequest(
        class_meta=barb_meta, main_stat=0, weapon=basic_weapon, skill=basic_skill,
        vulnerable_uptime=1.0,
    )
    r = calculate(req)
    # 5000 × 1.2 = 6000
    assert r.expected_hit == pytest.approx(6000)


def test_crit_dmg_affix_only_applies_in_crit_branch(barb_meta, basic_weapon, basic_skill):
    affixes = (Affix("CritDmg", 1.0, AdditiveCondition.ON_CRIT),)  # +100%
    req_no_crit = DamageRequest(
        class_meta=barb_meta, main_stat=0, weapon=basic_weapon, skill=basic_skill,
        affixes=affixes, crit_chance=0.0,
    )
    req_full_crit = DamageRequest(
        class_meta=barb_meta, main_stat=0, weapon=basic_weapon, skill=basic_skill,
        affixes=affixes, crit_chance=1.0,
    )
    r1 = calculate(req_no_crit)
    r2 = calculate(req_full_crit)
    assert r1.expected_hit == 5000  # unaffected
    # crit branch: 5000 × (1+1.0) × 1.5 = 15000
    assert r2.expected_hit == pytest.approx(15000)
