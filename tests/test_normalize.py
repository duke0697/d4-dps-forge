import pytest

from damage_engine.classes import get_class
from damage_engine.normalize import build_request, pct_to_decimal
from damage_engine.types import AdditiveCondition


def test_pct_to_decimal_handles_percent_and_decimal():
    assert pct_to_decimal(60.0) == 0.60
    assert pct_to_decimal(0.5) == 0.5
    assert pct_to_decimal(100.0) == 1.00
    assert pct_to_decimal(0.0) == 0.0


def test_build_request_normalizes_all_pcts():
    req = build_request(
        class_meta=get_class("barbarian"),
        main_stat=1000,
        weapon_min=4000, weapon_max=5000,
        skill_name="Test", skill_percent_pct=120, hits_per_second=1.5,
        crit_chance_pct=60, vulnerable_uptime_pct=70, overpower_chance_pct=5,
    )
    assert req.skill.skill_percent == 1.20
    assert req.crit_chance == 0.60
    assert req.vulnerable_uptime == 0.70
    assert req.overpower_chance == 0.05


def test_build_request_skips_empty_affix_rows():
    req = build_request(
        class_meta=get_class("barbarian"),
        main_stat=0, weapon_min=1, weapon_max=2,
        skill_name="X", skill_percent_pct=100, hits_per_second=1,
        affixes_raw=[
            {"label": "Crit Dmg", "value": 60, "condition": "on_crit"},
            {"label": "", "value": 0},
            {"label": "  ", "value": 999},
        ],
    )
    assert len(req.affixes) == 1
    assert req.affixes[0].label == "Crit Dmg"
    assert req.affixes[0].condition == AdditiveCondition.ON_CRIT


def test_build_request_globals_with_conditions():
    req = build_request(
        class_meta=get_class("barbarian"),
        main_stat=0, weapon_min=1, weapon_max=2,
        skill_name="X", skill_percent_pct=100, hits_per_second=1,
        globals_raw=[
            {"label": "Aspect A", "value": 30},
            {"label": "Aspect B", "value": 25, "requires_vulnerable": True},
        ],
    )
    assert len(req.globals) == 2
    assert req.globals[1].requires_vulnerable is True


def test_build_request_rejects_negative_main_stat():
    with pytest.raises(ValueError, match="main_stat"):
        build_request(
            class_meta=get_class("barbarian"),
            main_stat=-5, weapon_min=1, weapon_max=2,
            skill_name="X", skill_percent_pct=100, hits_per_second=1,
        )


def test_build_request_rejects_zero_hps():
    with pytest.raises(ValueError, match="hits_per_second"):
        build_request(
            class_meta=get_class("barbarian"),
            main_stat=0, weapon_min=1, weapon_max=2,
            skill_name="X", skill_percent_pct=100, hits_per_second=0,
        )


def test_build_request_rejects_out_of_range_crit():
    with pytest.raises(ValueError, match="crit_chance"):
        build_request(
            class_meta=get_class("barbarian"),
            main_stat=0, weapon_min=1, weapon_max=2,
            skill_name="X", skill_percent_pct=100, hits_per_second=1,
            crit_chance_pct=150,
        )
