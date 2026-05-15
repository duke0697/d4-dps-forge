"""核心计算入口：枚举 crit×vuln×op 8 分支，加权求期望。

DPS = E[per_hit] × HitsPerSecond × AttackSpeedMultiplier
"""
from damage_engine.formulas import (
    additive_for_branch, base_damage, globals_for_branch, main_stat_multiplier,
)
from damage_engine.overpower import (
    overpower_additive_bonus, overpower_x_multiplier,
)
from damage_engine.types import (
    BranchResult, DamageRequest, DamageResult, SkillDamageKind,
)

_CRIT_BASELINE = 1.50
_VULN_BASELINE = 1.20


def _allowed_branches(kind: SkillDamageKind) -> tuple[tuple[bool, bool, bool], ...]:
    """DoT 不暴击/不 OP；channeled 不 OP。"""
    crit_opts = (False,) if kind == SkillDamageKind.DOT else (False, True)
    op_opts = (False,) if kind in (SkillDamageKind.DOT, SkillDamageKind.CHANNELED) else (False, True)
    return tuple(
        (c, v, o) for c in crit_opts for v in (False, True) for o in op_opts
    )


def calculate(req: DamageRequest) -> DamageResult:
    base = base_damage(req.weapon, req.skill.skill_percent)
    ms_mult = main_stat_multiplier(req.class_meta, req.main_stat)

    kind = req.skill.damage_kind
    allowed = _allowed_branches(kind)
    crit_disabled = kind == SkillDamageKind.DOT
    op_disabled = kind in (SkillDamageKind.DOT, SkillDamageKind.CHANNELED)

    # 受限分支需重新归一化概率以保证总和 = 1
    crit_p = 0.0 if crit_disabled else req.crit_chance
    op_p = 0.0 if op_disabled else req.overpower_chance
    vuln_p = req.vulnerable_uptime

    branches: list[BranchResult] = []
    for is_crit, is_vuln, is_op in allowed:
        p_c = crit_p if is_crit else (1.0 - crit_p)
        p_v = vuln_p if is_vuln else (1.0 - vuln_p)
        p_o = op_p if is_op else (1.0 - op_p)
        prob = p_c * p_v * p_o
        if prob <= 0.0:
            continue

        add = additive_for_branch(
            req.affixes, is_crit=is_crit, is_vuln=is_vuln, is_op=is_op,
        )
        if is_op:
            add += overpower_additive_bonus(req.overpower)

        glob = globals_for_branch(
            req.globals, is_crit=is_crit, is_vuln=is_vuln, is_op=is_op,
        )
        if is_crit:
            glob *= _CRIT_BASELINE
        if is_vuln:
            glob *= _VULN_BASELINE
        if is_op:
            glob *= overpower_x_multiplier(req.overpower.current_life_pct)

        per_hit = base * ms_mult * (1.0 + add) * glob
        branches.append(BranchResult(
            crit=is_crit, vulnerable=is_vuln, overpower=is_op,
            probability=prob, additive_total=add, global_product=glob,
            per_hit_damage=per_hit, weighted_damage=per_hit * prob,
        ))

    expected = sum(b.weighted_damage for b in branches)
    dps = expected * req.skill.hits_per_second * req.attack_speed_multiplier
    return DamageResult(
        expected_hit=expected, dps=dps, base_damage=base,
        main_stat_multiplier=ms_mult, branches=tuple(branches),
    )
