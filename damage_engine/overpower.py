"""Overpower 公式（D4 S13 验证）：
  [x] 系数: 1 + 0.5 × CurrentLife%
  加法贡献: (1 + Fortify/BaseLife) × (MaxLife - BaseLife) / BaseLife
"""
from damage_engine.types import OverpowerInputs


def overpower_x_multiplier(current_life_pct: float) -> float:
    return 1.0 + 0.5 * current_life_pct


def overpower_additive_bonus(op: OverpowerInputs) -> float:
    if op.base_life <= 0.0:
        return 0.0
    fortify_factor = 1.0 + op.current_fortify / op.base_life
    bonus_life_factor = max(0.0, op.max_life - op.base_life) / op.base_life
    return fortify_factor * bonus_life_factor
