"""伤害公式各乘区独立函数，纯函数。"""
from typing import Iterable

from damage_engine.types import (
    AdditiveCondition, Affix, ClassMeta, GlobalMultiplier, Weapon,
)


def base_damage(weapon: Weapon, skill_percent: float) -> float:
    return weapon.avg * skill_percent


def main_stat_multiplier(meta: ClassMeta, main_stat: float) -> float:
    return 1.0 + meta.main_stat_coef * main_stat


def additive_for_branch(
    affixes: Iterable[Affix], *, is_crit: bool, is_vuln: bool, is_op: bool
) -> float:
    total = 0.0
    for a in affixes:
        c = a.condition
        if c == AdditiveCondition.ALWAYS:
            total += a.value
        elif c == AdditiveCondition.ON_CRIT and is_crit:
            total += a.value
        elif c == AdditiveCondition.ON_VULNERABLE and is_vuln:
            total += a.value
        elif c == AdditiveCondition.ON_OVERPOWER and is_op:
            total += a.value
    return total


def globals_for_branch(
    globals_: Iterable[GlobalMultiplier],
    *, is_crit: bool, is_vuln: bool, is_op: bool,
) -> float:
    product = 1.0
    for g in globals_:
        if g.requires_crit and not is_crit:
            continue
        if g.requires_vulnerable and not is_vuln:
            continue
        if g.requires_overpower and not is_op:
            continue
        product *= 1.0 + g.value
    return product
