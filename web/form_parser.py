"""HTML 表单 → DamageRequest 解析。
- 单值字段直接读
- 变长行用 getlist("affix_label[]") 等
- 空 label 行视为占位忽略
"""
from starlette.datastructures import FormData

from damage_engine.classes import get_class
from damage_engine.normalize import build_request
from damage_engine.types import DamageRequest


def _f(form: FormData, key: str, default: float = 0.0) -> float:
    v = form.get(key)
    if v is None or v == "":
        return default
    return float(v)


def _s(form: FormData, key: str, default: str = "") -> str:
    v = form.get(key)
    return str(v) if v is not None else default


def parse_form(form: FormData) -> DamageRequest:
    affix_labels = form.getlist("affix_label[]")
    affix_values = form.getlist("affix_value[]")
    affix_conds = form.getlist("affix_condition[]")
    affixes_raw = [
        {"label": l, "value": v, "condition": c}
        for l, v, c in zip(affix_labels, affix_values, affix_conds)
        if str(l).strip() and str(v).strip()
    ]

    global_labels = form.getlist("global_label[]")
    global_values = form.getlist("global_value[]")
    global_conditions = form.getlist("global_condition[]")

    globals_raw = []
    for i, (l, v) in enumerate(zip(global_labels, global_values)):
        if not str(l).strip() or not str(v).strip():
            continue
        cond = global_conditions[i] if i < len(global_conditions) else ""
        cond_set = {c.strip() for c in str(cond).split("+") if c.strip()}
        globals_raw.append({
            "label": l, "value": v,
            "requires_crit": "crit" in cond_set,
            "requires_vulnerable": "vuln" in cond_set,
            "requires_overpower": "op" in cond_set,
        })

    return build_request(
        class_meta=get_class(_s(form, "class", "barbarian")),
        main_stat=_f(form, "main_stat"),
        weapon_min=_f(form, "weapon_min"),
        weapon_max=_f(form, "weapon_max"),
        skill_name=_s(form, "skill_name", "Skill"),
        skill_percent_pct=_f(form, "skill_percent"),
        hits_per_second=_f(form, "hits_per_second", 1.0),
        skill_kind=_s(form, "skill_kind", "direct"),
        affixes_raw=affixes_raw,
        globals_raw=globals_raw,
        crit_chance_pct=_f(form, "crit_chance"),
        vulnerable_uptime_pct=_f(form, "vulnerable_uptime"),
        overpower_chance_pct=_f(form, "overpower_chance"),
        op_current_life_pct=_f(form, "op_current_life_pct", 100.0),
        op_max_life=_f(form, "op_max_life"),
        op_base_life=_f(form, "op_base_life"),
        op_current_fortify=_f(form, "op_current_fortify"),
        attack_speed_multiplier=_f(form, "attack_speed_multiplier", 1.0),
    )
