"""d2core build 导入器：API fetch → 中间 dict → DamageRequest。"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from damage_engine.classes import get_class
from damage_engine.d2core_data import D2DataCache
from damage_engine.d2core_mappings import (
    BASE_CRIT_CHANCE, BASE_OVERpower_CHANCE, CLASS_NAME_MAP,
    DEFAULT_HITS_PER_SECOND, DEFAULT_VULNERABLE_UPTIME,
    PARAGON_STAT_PER_BOARD, WEAPON_DEFAULTS, OutputField, classify_mod,
)
from damage_engine.normalize import build_request
from damage_engine.types import CharacterClass, DamageRequest

API_URL = "https://tcb-api.tencentcloudapi.com/web?env=diablocore-4gkv4qjs9c6a0b40"
BD_RE = re.compile(r"bd=([A-Za-z0-9]+)")
SKILL_DAMAGE_PCT_RE = re.compile(r"\{val1\}(\d+(?:\.\d+)?)%")


@dataclass
class ImportWarning:
    field: str
    message: str
    severity: str  # "critical" | "warning" | "info"


@dataclass
class ImportResult:
    bd_id: str
    intermediate_dict: dict
    damage_request: DamageRequest | None = None
    warnings: list[ImportWarning] = field(default_factory=list)
    _data_cache: D2DataCache | None = None


def extract_bd_id(url_or_id: str) -> str:
    m = BD_RE.search(url_or_id)
    if m:
        return m.group(1)
    if re.match(r"^[A-Za-z0-9]+$", url_or_id) and len(url_or_id) <= 8:
        return url_or_id
    raise ValueError(f"Cannot extract bd ID from: {url_or_id}")


def fetch_build(bd_id: str, cache_dir: Path | None = None) -> dict:
    """从 d2core API 获取 build（或读缓存）。"""
    if cache_dir is None:
        cache_dir = Path(__file__).resolve().parent.parent / "fixtures" / "d2cache"
    cache_file = cache_dir / f"{bd_id}.json"

    if cache_file.exists():
        with open(cache_file, "r", encoding="utf-8") as f:
            cached = json.load(f)
        if isinstance(cached, dict) and "_id" in cached:
            return cached

    body = json.dumps({
        "action": "functions.invokeFunction",
        "dataVersion": "2020-01-10",
        "env": "diablocore-4gkv4qjs9c6a0b40",
        "function_name": "function-planner-queryplan",
        "request_data": json.dumps({"bd": bd_id, "enableVariant": True, "token": ""}),
    }).encode()

    req = urllib.request.Request(API_URL, data=body, headers={
        "Content-Type": "application/json;charset=UTF-8",
        "Origin": "https://www.d2core.com",
        "Referer": "https://www.d2core.com/",
        "x-sdk-version": "@cloudbase/js-sdk/1.7.2",
    })

    with urllib.request.urlopen(req, timeout=15) as resp:
        raw = json.loads(resp.read())
    inner = json.loads(raw["data"]["response_data"])
    build = inner["data"]

    cache_dir.mkdir(parents=True, exist_ok=True)
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(build, f, ensure_ascii=False, indent=2)

    return build


def import_from_d2core(
    bd_id: str,
    variant_index: int = 0,
    cache_dir: Path | None = None,
    data_cache: D2DataCache | None = None,
) -> ImportResult:
    """主入口：从 bd ID 导入，返回 ImportResult。"""
    warnings: list[ImportWarning] = []
    dc = data_cache or D2DataCache.default()

    try:
        build = fetch_build(bd_id, cache_dir)
    except Exception as e:
        return ImportResult(
            bd_id=bd_id, intermediate_dict={},
            warnings=[ImportWarning("fetch", str(e), "critical")],
        )

    char_class = CLASS_NAME_MAP.get(build.get("char", ""))
    if char_class is None:
        return ImportResult(
            bd_id=bd_id, intermediate_dict={},
            warnings=[ImportWarning("class", f"Unknown class: {build.get('char')}", "critical")],
        )

    variants = build.get("variants", [])
    if variant_index >= len(variants):
        return ImportResult(
            bd_id=bd_id, intermediate_dict={},
            warnings=[ImportWarning("variant", f"Index {variant_index} >= {len(variants)} variants", "critical")],
        )

    v = variants[variant_index]
    class_meta = get_class(char_class)

    intermediate: dict[str, Any] = {}
    intermediate["class"] = char_class.value

    main_stat, ms_warnings = _extract_main_stat(v.get("gear", {}), dc)
    warnings.extend(ms_warnings)
    paragon_boards = v.get("paragon", {})
    paragon_estimate = len(paragon_boards) * PARAGON_STAT_PER_BOARD
    intermediate["main_stat"] = main_stat + paragon_estimate
    if paragon_estimate > 0:
        warnings.append(ImportWarning(
            "main_stat", f"Includes estimated +{paragon_estimate:.0f} from {len(paragon_boards)} paragon boards", "warning",
        ))

    weapon, wp_warnings = _extract_weapon(v, build.get("uniqueKeys", []), dc)
    warnings.extend(wp_warnings)
    intermediate["weapon"] = {"min": weapon[0], "max": weapon[1]}

    skill, sk_warnings = _extract_skill(v.get("equipSkills", []), v.get("skill", {}),
                                        build["char"].lower(), dc)
    warnings.extend(sk_warnings)
    intermediate["skill"] = skill

    affixes, aff_warnings = _extract_affixes(v.get("gear", {}), dc)
    warnings.extend(aff_warnings)
    intermediate["affixes"] = affixes

    globals_list, glob_warnings = _extract_globals(build.get("legendaryKeys", []),
                                                    v.get("gear", {}), dc)
    warnings.extend(glob_warnings)
    intermediate["globals"] = globals_list

    crit_chance = _extract_crit_chance(v.get("gear", {}))
    intermediate["crit_chance"] = crit_chance

    intermediate["vulnerable_uptime"] = DEFAULT_VULNERABLE_UPTIME
    warnings.append(ImportWarning(
        "vulnerable_uptime", f"Default {DEFAULT_VULNERABLE_UPTIME*100:.0f}% (gameplay assumption)", "info",
    ))

    op_chance = _extract_overpower_chance(v.get("gear", {}))
    intermediate["overpower_chance"] = op_chance

    max_life, base_life = _extract_life(v.get("gear", {}), class_meta)
    base_life_default = class_meta.base_life_default_lvl100
    intermediate["overpower"] = {
        "current_life_pct": 100,
        "max_life": max_life if max_life > 0 else base_life_default,
        "base_life": base_life if base_life > 0 else base_life_default,
        "current_fortify": max_life if max_life > 0 else base_life_default,
    }

    intermediate["attack_speed_multiplier"] = _extract_attack_speed(v.get("gear", {}))

    intermediate["_meta"] = {
        "source_bd_id": bd_id,
        "source_url": f"https://www.d2core.com/d4/planner?bd={bd_id}",
        "variant_index": variant_index,
        "variant_name": v.get("name", ""),
        "build_title": build.get("title", ""),
        "season": build.get("season"),
        "char": build.get("char"),
        "warnings": [{"field": w.field, "message": w.message, "severity": w.severity} for w in warnings],
    }

    try:
        req = _build_damage_request(intermediate)
    except (ValueError, KeyError) as e:
        warnings.append(ImportWarning("damage_request", str(e), "critical"))
        return ImportResult(bd_id=bd_id, intermediate_dict=intermediate, warnings=warnings)

    return ImportResult(bd_id=bd_id, intermediate_dict=intermediate,
                        damage_request=req, warnings=warnings)


def _build_damage_request(intermediate: dict) -> DamageRequest:
    return build_request(
        class_meta=get_class(intermediate["class"]),
        main_stat=float(intermediate["main_stat"]),
        weapon_min=float(intermediate["weapon"]["min"]),
        weapon_max=float(intermediate["weapon"]["max"]),
        skill_name=str(intermediate["skill"]["name"]),
        skill_percent_pct=float(intermediate["skill"]["percent"]),
        hits_per_second=float(intermediate["skill"]["hits_per_second"]),
        skill_kind=str(intermediate["skill"].get("kind", "direct")),
        affixes_raw=list(intermediate.get("affixes") or []),
        globals_raw=list(intermediate.get("globals") or []),
        crit_chance_pct=float(intermediate.get("crit_chance", 0)),
        vulnerable_uptime_pct=float(intermediate.get("vulnerable_uptime", 0)),
        overpower_chance_pct=float(intermediate.get("overpower_chance", 0)),
        op_current_life_pct=float(intermediate.get("overpower", {}).get("current_life_pct", 100)),
        op_max_life=float(intermediate.get("overpower", {}).get("max_life", 0)),
        op_base_life=float(intermediate.get("overpower", {}).get("base_life", 0)),
        op_current_fortify=float(intermediate.get("overpower", {}).get("current_fortify", 0)),
        attack_speed_multiplier=float(intermediate.get("attack_speed_multiplier", 1.0)),
    )


def _extract_main_stat(gear: dict, dc: D2DataCache) -> tuple[float, list[ImportWarning]]:
    total = 0.0
    for slot_data in gear.values():
        for mod in slot_data.get("mods", []):
            rule = classify_mod(mod["name"])
            if rule and rule.output == OutputField.MAIN_STAT:
                total += float(mod.get("value", 0))
    return total, []


def _extract_weapon(variant: dict, unique_keys: list[str],
                    dc: D2DataCache) -> tuple[tuple[float, float], list[ImportWarning]]:
    weapon_slot = variant.get("gear", {}).get("5", {})
    warnings: list[ImportWarning] = []

    # Try to find weapon type from uniqueKeys
    weapon_type = "2H"
    for uk in unique_keys:
        uk_clean = re.sub(r"_x\d+$", "", uk)
        for wt in WEAPON_DEFAULTS:
            if wt.lower() in uk_clean.lower():
                weapon_type = wt
                break

    default_min, default_max = WEAPON_DEFAULTS.get(weapon_type, WEAPON_DEFAULTS["2H"])
    warnings.append(ImportWarning(
        "weapon", f"Estimated {weapon_type} base damage ({default_min}-{default_max})", "warning",
    ))
    return (default_min, default_max), warnings


def _extract_skill(equip_skills: list[dict], skill_ranks: dict,
                   class_name: str, dc: D2DataCache) -> tuple[dict, list[ImportWarning]]:
    warnings: list[ImportWarning] = []
    st = dc.skilltree(class_name)
    skills_by_key = st.get("by_key", {})

    # 优先选非召唤/非位移/非大招的直接伤害技能
    summon_keys = {"skeleton_warrior", "skeleton_mage", "golem", "army_of_the_dead",
                   "raise_skeleton", "command_golem"}
    utility_keys = {"blood_mist", "decrepify", "corpse_tendrils", "bone_prison",
                    "iron_maiden", "corpse_explosion", "curses"}

    chosen = None
    chosen_key = ""
    chosen_rank = 1

    for es in equip_skills:
        key = es.get("key", "")
        if any(sk in key for sk in summon_keys):
            continue
        if any(uk in key for uk in utility_keys):
            continue
        chosen = es
        chosen_key = key
        chosen_rank = es.get("rank", 1)
        break

    # Fallback: pick minion skill (common for summoner builds)
    if chosen is None:
        for es in equip_skills:
            key = es.get("key", "")
            if "skeleton_mage" in key:
                chosen = es
                chosen_key = "skeleton_mage"
                chosen_rank = es.get("rank", 1)
                break

    # Last resort
    if chosen is None and equip_skills:
        chosen = equip_skills[0]
        chosen_key = chosen.get("key", "")
        chosen_rank = chosen.get("rank", 1)

    if chosen is None:
        return {
            "name": "Unknown Skill", "percent": 100, "hits_per_second": 1.0, "kind": "direct",
        }, [ImportWarning("skill", "No skill found", "critical")]

    # Look up skill data
    skill_data = skills_by_key.get(chosen_key, {})
    skill_name_zh = skill_data.get("name", chosen_key)
    skill_desc = skill_data.get("desc", [])

    # Extract base damage percent from desc
    percent = 100.0
    desc_text = " ".join(skill_desc) if isinstance(skill_desc, list) else str(skill_desc)
    m = SKILL_DAMAGE_PCT_RE.search(desc_text)
    if m:
        percent = float(m.group(1))
    elif chosen_rank > 1:
        percent = 100 + (chosen_rank - 1) * 10  # rough estimate

    hits = DEFAULT_HITS_PER_SECOND
    kind = "direct"
    if "dot" in chosen_key.lower() or "blight" in chosen_key.lower():
        kind = "dot"
    if "channel" in chosen_key.lower() or "incinerate" in chosen_key.lower():
        kind = "channeled"

    warnings.append(ImportWarning(
        "skill", f"Selected '{skill_name_zh}' (rank {chosen_rank}, {percent}%), hits_per_second defaults to {hits}", "warning",
    ))

    return {
        "name": skill_name_zh,
        "percent": percent,
        "hits_per_second": hits,
        "kind": kind,
    }, warnings


def _extract_affixes(gear: dict, dc: D2DataCache) -> tuple[list[dict], list[ImportWarning]]:
    affixes: list[dict] = []
    warnings: list[ImportWarning] = []

    for slot_data in gear.values():
        for mod in slot_data.get("mods", []):
            mod_name = mod["name"]
            value = float(mod.get("value", 0))
            if value <= 0:
                continue
            rule = classify_mod(mod_name)
            if rule is None or rule.output != OutputField.AFFIX:
                continue
            label = rule.label_zh or dc.lookup_affix_label(mod_name) or mod_name
            affixes.append({
                "label": label,
                "value": value if value < 1 else value / 100,  # 已经是 decimal 格式就直接用
                "condition": rule.condition,
            })

    return affixes, warnings


def _extract_globals(legendary_keys: list[str], gear: dict,
                     dc: D2DataCache) -> tuple[list[dict], list[ImportWarning]]:
    globals_list: list[dict] = []
    warnings: list[ImportWarning] = []

    for lk in legendary_keys:
        aspect = dc.lookup_aspect(lk)
        if not aspect:
            warnings.append(ImportWarning("global", f"Aspect not found: {lk}", "info"))
            continue
        name = aspect.get("name", lk)
        desc = aspect.get("affixesDesc", "")
        val = dc.parse_aspect_value(desc)

        requires_crit = False
        requires_vulnerable = False
        requires_overpower = False
        desc_lower = desc.lower()
        if "暴击" in desc or "crit" in desc_lower:
            requires_crit = True
        if "易伤" in desc or "vulnerable" in desc_lower:
            requires_vulnerable = True
        if "压制" in desc or "overpower" in desc_lower:
            requires_overpower = True

        if val is None:
            val = 0.25
            warnings.append(ImportWarning("global", f"Could not parse value from '{name}', defaulting to 25%", "warning"))
        else:
            warnings.append(ImportWarning("global", f"Aspect '{name}' using max range value {val*100:.0f}%", "info"))

        globals_list.append({
            "label": name,
            "value": val * 100,  # build_request takes percentage points
            "requires_crit": requires_crit,
            "requires_vulnerable": requires_vulnerable,
            "requires_overpower": requires_overpower,
        })

    return globals_list, warnings


def _extract_crit_chance(gear: dict) -> float:
    total = BASE_CRIT_CHANCE
    for slot_data in gear.values():
        for mod in slot_data.get("mods", []):
            rule = classify_mod(mod["name"])
            if rule and rule.output == OutputField.CRIT_CHANCE:
                total += float(mod.get("value", 0))
    return total * 100  # percentage points for build_request


def _extract_overpower_chance(gear: dict) -> float:
    return BASE_OVERpower_CHANCE * 100


def _extract_life(gear: dict, class_meta) -> tuple[float, float]:
    total_life = 0.0
    for slot_data in gear.values():
        for mod in slot_data.get("mods", []):
            rule = classify_mod(mod["name"])
            if rule and rule.output == OutputField.MAX_LIFE:
                total_life += float(mod.get("value", 0))
    return total_life, class_meta.base_life_default_lvl100


def _extract_attack_speed(gear: dict) -> float:
    total = 1.0
    for slot_data in gear.values():
        for mod in slot_data.get("mods", []):
            rule = classify_mod(mod["name"])
            if rule and rule.output == OutputField.ATTACK_SPEED:
                v = float(mod.get("value", 0))
                total += v if v < 1 else v / 100
    return total
