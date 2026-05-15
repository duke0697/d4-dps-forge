"""d2core 导入器测试。"""
import json
from pathlib import Path

import pytest

from damage_engine.d2core_importer import (
    ImportResult, ImportWarning, _extract_affixes, extract_bd_id,
    _extract_crit_chance, _extract_globals, _extract_life,
    _extract_main_stat, _extract_skill, _extract_weapon,
    fetch_build, import_from_d2core,
)
from damage_engine.d2core_data import D2DataCache
from damage_engine.d2core_mappings import classify_mod, OutputField, CLASS_NAME_MAP
from damage_engine.classes import get_class
from damage_engine.types import CharacterClass


FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


@pytest.fixture(scope="module")
def data_cache():
    return D2DataCache(FIXTURES / "d2data")


@pytest.fixture(scope="module")
def build_1t85():
    with open(FIXTURES / "imported_1T85.json", "r", encoding="utf-8") as f:
        raw = json.load(f)
    inner = json.loads(raw["data"]["response_data"])
    return inner["data"]


# ── URL parsing ──

def test_extract_bd_id_from_url():
    assert extract_bd_id("https://www.d2core.com/d4/planner?bd=1T85") == "1T85"
    assert extract_bd_id("?bd=ABC123") == "ABC123"
    assert extract_bd_id("1T85") == "1T85"


def test_extract_bd_id_invalid():
    with pytest.raises(ValueError):
        extract_bd_id("https://example.com/foo")


# ── Mod classification ──

def test_classify_core_stat():
    assert classify_mod("S04_CoreStat_Intelligence").output == OutputField.MAIN_STAT
    assert classify_mod("X2_CoreStat_Intelligence_Greater").output == OutputField.MAIN_STAT
    assert classify_mod("X2_Transfiguration_CoreStat_Intelligence_Lesser").output == OutputField.MAIN_STAT


def test_classify_crit_chance():
    assert classify_mod("S04_CritChance").output == OutputField.CRIT_CHANCE
    assert classify_mod("S04_CritChanceJewelry").output == OutputField.CRIT_CHANCE


def test_classify_damage_affixes():
    rule = classify_mod("S04_Damage_All")
    assert rule.output == OutputField.AFFIX
    assert rule.condition == "always"

    rule = classify_mod("X2_CritDamage_Greater")
    assert rule.output == OutputField.AFFIX
    assert rule.condition == "on_crit"

    rule = classify_mod("X2_Damage_to_Vulnerable_Greater")
    assert rule.output == OutputField.AFFIX
    assert rule.condition == "on_vulnerable"


def test_classify_life():
    assert classify_mod("S04_Life").output == OutputField.MAX_LIFE
    assert classify_mod("Tempered_Generic_LifeMax_Tier3").output == OutputField.MAX_LIFE


def test_classify_ignore_defensive():
    assert classify_mod("S04_Armor").output == OutputField.IGNORE
    assert classify_mod("S04_Movement_Speed").output == OutputField.IGNORE
    assert classify_mod("Tempered_CDR_Skill_Barb_Tier3").output == OutputField.IGNORE


# ── Main stat extraction ──

def test_extract_main_stat_from_gear(data_cache):
    gear = {
        "0": {"mods": [{"name": "S04_CoreStat_Intelligence", "value": 121}]},
        "3": {"mods": [{"name": "S04_CoreStat_Intelligence", "value": 121}]},
    }
    total, warnings = _extract_main_stat(gear, data_cache)
    assert total == 242


# ── Weapon extraction ──

def test_extract_weapon_defaults():
    variant = {"gear": {"5": {"mods": []}}}
    dmg, warnings = _extract_weapon(variant, [], D2DataCache.default())
    assert dmg[0] > 4000
    assert dmg[1] > 5000
    assert any("Estimated" in w.message for w in warnings)


# ── Skill extraction ──

def test_extract_skill_finds_damage_skill(data_cache):
    equip_skills = [
        {"key": "necromancer_skeleton_warrior", "rank": 15},
        {"key": "necromancer_blight", "rank": 1},
    ]
    skill, warnings = _extract_skill(equip_skills, {}, "necromancer", data_cache)
    assert "blight" in skill["name"].lower() or "枯萎" in skill["name"]


def test_extract_skill_fallback_minion(data_cache):
    equip_skills = [
        {"key": "necromancer_skeleton_warrior", "rank": 15},
        {"key": "necromancer_skeleton_mage", "rank": 15},
    ]
    skill, warnings = _extract_skill(equip_skills, {}, "necromancer", data_cache)
    assert skill["name"] != "Unknown Skill"


# ── Crit chance extraction ──

def test_extract_crit_chance():
    gear = {
        "2": {"mods": [{"name": "S04_CritChance", "value": 0.085}]},
        "9": {"mods": [{"name": "S04_CritChanceJewelry", "value": 0.05}]},
    }
    crit = _extract_crit_chance(gear)
    assert crit == 18.5  # 5% base + 8.5% + 5%


# ── Affix extraction ──

def test_extract_affixes_skips_zero_values(data_cache):
    gear = {
        "2": {"mods": [
            {"name": "X2_CritDamage_Greater", "value": 0.5},
            {"name": "S04_Damage_All", "value": 0},
        ]},
    }
    affixes, warnings = _extract_affixes(gear, data_cache)
    assert len(affixes) == 1
    assert affixes[0]["condition"] == "on_crit"


# ── Life extraction ──

def test_extract_life():
    gear = {
        "0": {"mods": [{"name": "S04_Life", "value": 1450}]},
        "1": {"mods": [{"name": "S04_Life", "value": 1450}]},
    }
    from damage_engine.classes import get_class
    cm = get_class("necromancer")
    max_life, base_life = _extract_life(gear, cm)
    assert max_life == 2900
    assert base_life == 7500


# ── Data cache ──

def test_data_cache_loads_affixes(data_cache):
    assert len(data_cache.affixes) > 500


def test_data_cache_lookup_affix(data_cache):
    label = data_cache.lookup_affix_label("S04_Life")
    assert len(label) > 0


def test_data_cache_lookup_aspect(data_cache):
    aspect = data_cache.lookup_aspect("Affix_legendary_necro_127")
    if aspect:
        assert "name" in aspect


def test_data_cache_skilltree(data_cache):
    st = data_cache.skilltree("necromancer")
    assert "by_id" in st
    assert len(st["by_id"]) > 10


# ── Full import integration ──

def test_import_1t85_from_fixture(build_1t85):
    """Full import from pre-downloaded fixture."""
    # Write to cache so fetch_build reads it
    cache_dir = FIXTURES / "d2cache"
    cache_dir.mkdir(exist_ok=True)
    with open(cache_dir / "1T85.json", "w", encoding="utf-8") as f:
        json.dump(build_1t85, f, ensure_ascii=False)

    result = import_from_d2core("1T85", cache_dir=cache_dir)
    assert result.bd_id == "1T85"
    assert result.damage_request is not None
    assert result.damage_request.class_meta.name == CharacterClass.NECROMANCER
    di = result.intermediate_dict
    assert di["class"] == "necromancer"
    assert "main_stat" in di
    assert "weapon" in di
    assert "skill" in di
    assert "affixes" in di
    assert "globals" in di
    assert "_meta" in di
    assert len(result.warnings) >= 0


def test_imported_intermediate_is_calculable(build_1t85):
    """Intermediate dict can be fed to calculate()."""
    cache_dir = FIXTURES / "d2cache"
    result = import_from_d2core("1T85", cache_dir=cache_dir)
    assert result.damage_request is not None
    from damage_engine import calculate
    dps_result = calculate(result.damage_request)
    assert dps_result.dps > 0
    assert dps_result.expected_hit > 0


def test_class_name_map_complete():
    assert len(CLASS_NAME_MAP) == 6
    for name in ["Barbarian", "Sorcerer", "Necromancer", "Rogue", "Druid", "Spiritborn"]:
        assert name in CLASS_NAME_MAP
        assert isinstance(CLASS_NAME_MAP[name], CharacterClass)
