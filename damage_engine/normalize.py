"""输入规范化：表单/YAML 收百分点（60 表示 60%），引擎吃 decimal（0.60）。
单一职责：边界归一化 + 校验。
"""
import math

from damage_engine.types import (
    AdditiveCondition, Affix, ClassMeta, DamageRequest, GlobalMultiplier,
    OverpowerInputs, SkillDamageKind, SkillInput, Weapon,
)


def pct_to_decimal(p: float) -> float:
    """60 -> 0.60；已是 decimal 也接受（启发式：>1 视为百分点）"""
    return p / 100.0 if p > 1.0 else p


def _check_finite(name: str, v: float) -> float:
    if not math.isfinite(v):
        raise ValueError(f"{name} must be finite (got {v})")
    return v


def _check_nonneg_finite(name: str, v: float) -> float:
    _check_finite(name, v)
    if v < 0:
        raise ValueError(f"{name} must be non-negative (got {v})")
    return v


def _clamp01(name: str, v: float) -> float:
    _check_finite(name, v)
    if not (0.0 <= v <= 1.0):
        raise ValueError(f"{name} must be in [0,1] after normalization, got {v}")
    return v


def build_request(
    *,
    class_meta: ClassMeta,
    main_stat: float,
    weapon_min: float,
    weapon_max: float,
    skill_name: str,
    skill_percent_pct: float,        # 收百分点
    hits_per_second: float,
    skill_kind: str = "direct",
    affixes_raw: list[dict] | None = None,
    globals_raw: list[dict] | None = None,
    crit_chance_pct: float = 0.0,
    vulnerable_uptime_pct: float = 0.0,
    overpower_chance_pct: float = 0.0,
    op_current_life_pct: float = 100.0,
    op_max_life: float = 0.0,
    op_base_life: float = 0.0,
    op_current_fortify: float = 0.0,
    attack_speed_multiplier: float = 1.0,
) -> DamageRequest:
    if main_stat < 0:
        raise ValueError("main_stat must be non-negative")
    _check_finite("main_stat", main_stat)
    _check_nonneg_finite("skill_percent", pct_to_decimal(skill_percent_pct))
    _check_nonneg_finite("weapon_min", weapon_min)
    _check_nonneg_finite("weapon_max", weapon_max)
    _check_nonneg_finite("attack_speed_multiplier", attack_speed_multiplier)
    if hits_per_second <= 0 or not math.isfinite(hits_per_second):
        raise ValueError("hits_per_second must be positive")
    if attack_speed_multiplier <= 0:
        raise ValueError("attack_speed_multiplier must be positive")

    affixes = tuple(
        Affix(
            label=str(a["label"]).strip(),
            value=pct_to_decimal(float(a["value"])),
            condition=AdditiveCondition(a.get("condition", "always")),
        )
        for a in (affixes_raw or [])
        if str(a.get("label", "")).strip()
    )
    globals_ = tuple(
        GlobalMultiplier(
            label=str(g["label"]).strip(),
            value=pct_to_decimal(float(g["value"])),
            requires_crit=bool(g.get("requires_crit", False)),
            requires_vulnerable=bool(g.get("requires_vulnerable", False)),
            requires_overpower=bool(g.get("requires_overpower", False)),
        )
        for g in (globals_raw or [])
        if str(g.get("label", "")).strip()
    )

    return DamageRequest(
        class_meta=class_meta,
        main_stat=main_stat,
        weapon=Weapon(min_damage=weapon_min, max_damage=weapon_max),
        skill=SkillInput(
            name=skill_name,
            skill_percent=pct_to_decimal(skill_percent_pct),
            hits_per_second=hits_per_second,
            damage_kind=SkillDamageKind(skill_kind),
        ),
        affixes=affixes,
        globals=globals_,
        crit_chance=_clamp01("crit_chance", pct_to_decimal(crit_chance_pct)),
        vulnerable_uptime=_clamp01("vulnerable_uptime", pct_to_decimal(vulnerable_uptime_pct)),
        overpower_chance=_clamp01("overpower_chance", pct_to_decimal(overpower_chance_pct)),
        overpower=OverpowerInputs(
            current_life_pct=_clamp01("current_life_pct", pct_to_decimal(op_current_life_pct)),
            max_life=max(0.0, op_max_life),
            base_life=max(0.0, op_base_life),
            current_fortify=max(0.0, op_current_fortify),
        ),
        attack_speed_multiplier=attack_speed_multiplier,
    )
