"""手算 golden case：每个数值在文件头注释里推导一次，引擎实测 == 手算。"""
import pytest

from damage_engine import calculate
from damage_engine.classes import get_class
from damage_engine.types import (
    AdditiveCondition, Affix, DamageRequest, GlobalMultiplier,
    OverpowerInputs, SkillInput, Weapon,
)


def test_golden_case_1_vanilla_no_modifiers():
    """Case 1: 野蛮人裸装无 crit/vuln/op
    手算: avg(2000,3000)=2500 × skill 1.5 = 3750
          × mainstat (1+0.001×500)=1.5 = 5625
          × add 0 → 5625
          × global 1 → 5625
          × no branch baseline → 5625 (单一分支, p=1)
    DPS = 5625 × hps 2 × as 1 = 11250
    """
    req = DamageRequest(
        class_meta=get_class("barbarian"),
        main_stat=500,
        weapon=Weapon(min_damage=2000, max_damage=3000),
        skill=SkillInput(name="Test", skill_percent=1.5, hits_per_second=2.0),
    )
    r = calculate(req)
    assert r.base_damage == 3750
    assert r.main_stat_multiplier == pytest.approx(1.5)
    assert r.expected_hit == pytest.approx(5625)
    assert r.dps == pytest.approx(11250)


def test_golden_case_2_full_crit_full_vuln_with_globals():
    """Case 2: 法师 100% crit + 100% vuln uptime + 一个 [x]30% aspect + +60% CritDmg + +40% VulnDmg
    所有分支收敛为单分支 (crit=T, vuln=T, op=F, p=1)：
    base = avg(1000,2000)=1500 × 2.0 = 3000
    mainstat = 1 + 0.001×1000 = 2.0
    additive = 0.60 (crit) + 0.40 (vuln) = 1.00 → ×(1+1)=×2
    globals = 1.30 (aspect) × 1.5 (crit baseline) × 1.2 (vuln baseline) = 2.34
    per_hit = 3000 × 2.0 × 2.0 × 2.34 = 28080
    DPS = 28080 × 1.0 × 1.0 = 28080
    """
    req = DamageRequest(
        class_meta=get_class("sorcerer"),
        main_stat=1000,
        weapon=Weapon(min_damage=1000, max_damage=2000),
        skill=SkillInput(name="Fireball", skill_percent=2.0, hits_per_second=1.0),
        affixes=(
            Affix("CritDmg", 0.60, AdditiveCondition.ON_CRIT),
            Affix("VulnDmg", 0.40, AdditiveCondition.ON_VULNERABLE),
        ),
        globals=(GlobalMultiplier("Aspect", 0.30),),
        crit_chance=1.0,
        vulnerable_uptime=1.0,
    )
    r = calculate(req)
    assert r.expected_hit == pytest.approx(28080)
    assert r.dps == pytest.approx(28080)


def test_golden_case_3_overpower_full_build():
    """Case 3: 野蛮人 OP 触发 + 满血 + 满 Fortify + bonus life
    OP inputs: current_life=100%, max_life=27000, base_life=9000, fortify=9000
      OP additive = (1 + 9000/9000) × (27000-9000)/9000 = 2 × 2 = 4.0
      OP [x] mult = 1 + 0.5 × 1.0 = 1.5
    100% OP chance, 0% crit, 0% vuln, no other affixes/globals:
    base = 5000 × 1.0 = 5000
    mainstat = 1.0
    additive = 0 + 4.0 (OP) = 4.0 → ×5.0
    globals = 1.5 (OP baseline)
    per_hit = 5000 × 1.0 × 5.0 × 1.5 = 37500
    """
    req = DamageRequest(
        class_meta=get_class("barbarian"),
        main_stat=0,
        weapon=Weapon(min_damage=4500, max_damage=5500),
        skill=SkillInput(name="HotA", skill_percent=1.0, hits_per_second=1.0),
        overpower_chance=1.0,
        overpower=OverpowerInputs(
            current_life_pct=1.0,
            max_life=27000, base_life=9000, current_fortify=9000,
        ),
    )
    r = calculate(req)
    assert r.expected_hit == pytest.approx(37500)
