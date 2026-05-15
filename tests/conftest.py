import pytest

from damage_engine import (
    AdditiveCondition, Affix, CharacterClass, ClassMeta, DamageRequest,
    GlobalMultiplier, OverpowerInputs, SkillDamageKind, SkillInput, Weapon,
)
from damage_engine.classes import get_class


@pytest.fixture
def barb_meta() -> ClassMeta:
    return get_class(CharacterClass.BARBARIAN)


@pytest.fixture
def basic_weapon() -> Weapon:
    return Weapon(min_damage=4500.0, max_damage=5500.0)  # avg 5000


@pytest.fixture
def basic_skill() -> SkillInput:
    return SkillInput(name="Test", skill_percent=1.0, hits_per_second=1.0)


@pytest.fixture
def minimal_request(barb_meta, basic_weapon, basic_skill) -> DamageRequest:
    return DamageRequest(
        class_meta=barb_meta, main_stat=0.0, weapon=basic_weapon, skill=basic_skill,
    )
