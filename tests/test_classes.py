import pytest

from damage_engine.classes import CLASSES, get_class
from damage_engine.types import CharacterClass


def test_all_six_classes_present():
    assert set(CLASSES.keys()) == set(CharacterClass)
    assert len(CLASSES) == 6


def test_main_stat_known_values():
    assert get_class("barbarian").main_stat == "strength"
    assert get_class("sorcerer").main_stat == "intelligence"
    assert get_class("rogue").main_stat == "dexterity"
    assert get_class("druid").main_stat == "willpower"
    assert get_class("spiritborn").main_stat == "willpower"


def test_main_stat_coef_positive():
    for meta in CLASSES.values():
        assert meta.main_stat_coef > 0


def test_base_life_positive():
    for meta in CLASSES.values():
        assert meta.base_life_default_lvl100 > 0


def test_get_class_invalid_raises():
    with pytest.raises(ValueError):
        get_class("paladin")
