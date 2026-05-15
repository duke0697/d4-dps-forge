from dataclasses import dataclass, field
from enum import Enum


class CharacterClass(str, Enum):
    BARBARIAN = "barbarian"
    SORCERER = "sorcerer"
    NECROMANCER = "necromancer"
    ROGUE = "rogue"
    DRUID = "druid"
    SPIRITBORN = "spiritborn"


class AdditiveCondition(str, Enum):
    ALWAYS = "always"
    ON_CRIT = "on_crit"
    ON_VULNERABLE = "on_vulnerable"
    ON_OVERPOWER = "on_overpower"


class SkillDamageKind(str, Enum):
    DIRECT = "direct"
    DOT = "dot"
    CHANNELED = "channeled"


@dataclass(frozen=True)
class ClassMeta:
    name: CharacterClass
    main_stat: str  # "strength" | "intelligence" | "dexterity" | "willpower"
    main_stat_coef: float            # decimal per point, e.g. 0.001 = +0.1%/point
    base_life_default_lvl100: float


@dataclass(frozen=True)
class Weapon:
    min_damage: float
    max_damage: float

    def __post_init__(self):
        if self.min_damage < 0 or self.max_damage < 0:
            raise ValueError("weapon damage must be non-negative")
        if self.min_damage > self.max_damage:
            raise ValueError("weapon min_damage > max_damage")

    @property
    def avg(self) -> float:
        return (self.min_damage + self.max_damage) / 2


@dataclass(frozen=True)
class SkillInput:
    name: str
    skill_percent: float             # decimal (1.20 = 120%)
    hits_per_second: float
    damage_kind: SkillDamageKind = SkillDamageKind.DIRECT


@dataclass(frozen=True)
class Affix:
    label: str
    value: float                     # decimal (0.60 = +60%)
    condition: AdditiveCondition = AdditiveCondition.ALWAYS


@dataclass(frozen=True)
class GlobalMultiplier:
    label: str
    value: float                     # decimal bonus (0.30 = ×1.30)
    requires_crit: bool = False
    requires_vulnerable: bool = False
    requires_overpower: bool = False


@dataclass(frozen=True)
class OverpowerInputs:
    current_life_pct: float = 1.0    # 0..1
    max_life: float = 0.0
    base_life: float = 0.0
    current_fortify: float = 0.0


@dataclass(frozen=True)
class DamageRequest:
    class_meta: ClassMeta
    main_stat: float
    weapon: Weapon
    skill: SkillInput
    affixes: tuple[Affix, ...] = field(default_factory=tuple)
    globals: tuple[GlobalMultiplier, ...] = field(default_factory=tuple)
    crit_chance: float = 0.0         # 0..1
    vulnerable_uptime: float = 0.0   # 0..1
    overpower_chance: float = 0.0    # 0..1
    overpower: OverpowerInputs = field(default_factory=OverpowerInputs)
    attack_speed_multiplier: float = 1.0


@dataclass(frozen=True)
class BranchResult:
    crit: bool
    vulnerable: bool
    overpower: bool
    probability: float
    additive_total: float
    global_product: float
    per_hit_damage: float
    weighted_damage: float


@dataclass(frozen=True)
class DamageResult:
    expected_hit: float
    dps: float
    base_damage: float
    main_stat_multiplier: float
    branches: tuple[BranchResult, ...]
