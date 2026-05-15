"""d2core 词缀 code → 引擎字段映射表。

所有规则用前缀匹配，新增 code 只需追加规则行。
"""
from dataclasses import dataclass
from enum import Enum

from damage_engine.types import AdditiveCondition, CharacterClass


class OutputField(str, Enum):
    MAIN_STAT = "main_stat"
    AFFIX = "affix"
    GLOBAL = "global"
    CRIT_CHANCE = "crit_chance"
    MAX_LIFE = "max_life"
    ATTACK_SPEED = "attack_speed"
    OVERPOWER_CHANCE = "overpower_chance"
    FORTIFY = "fortify"
    IGNORE = "ignore"


@dataclass(frozen=True)
class ModRule:
    prefix: str
    output: OutputField
    condition: str = "always"  # AdditiveCondition value
    label_zh: str = ""          # 中文标签（空则从 affix 数据查找）


# 规则按前缀匹配，优先精确匹配
MOD_RULES: list[ModRule] = [
    # ── 主属性 ──
    ModRule("S04_CoreStat_Intelligence", OutputField.MAIN_STAT, label_zh="智力"),
    ModRule("S04_CoreStat_Strength", OutputField.MAIN_STAT, label_zh="力量"),
    ModRule("S04_CoreStat_Dexterity", OutputField.MAIN_STAT, label_zh="敏捷"),
    ModRule("S04_CoreStat_Willpower", OutputField.MAIN_STAT, label_zh="意力"),
    ModRule("X2_CoreStat_Intelligence", OutputField.MAIN_STAT, label_zh="智力"),
    ModRule("X2_CoreStat_Strength", OutputField.MAIN_STAT, label_zh="力量"),
    ModRule("X2_CoreStat_Dexterity", OutputField.MAIN_STAT, label_zh="敏捷"),
    ModRule("X2_CoreStat_Willpower", OutputField.MAIN_STAT, label_zh="意力"),
    ModRule("X2_Transfiguration_CoreStat_Intelligence", OutputField.MAIN_STAT, label_zh="智力"),
    ModRule("X2_Transfiguration_CoreStat_Strength", OutputField.MAIN_STAT, label_zh="力量"),
    ModRule("X2_Transfiguration_CoreStat_Dexterity", OutputField.MAIN_STAT, label_zh="敏捷"),
    ModRule("X2_Transfiguration_CoreStat_Willpower", OutputField.MAIN_STAT, label_zh="意力"),

    # ── 暴击几率 ──
    ModRule("S04_CritChance", OutputField.CRIT_CHANCE),
    ModRule("S04_CritChanceJewelry", OutputField.CRIT_CHANCE),
    ModRule("Tempered_Generic_CritChance", OutputField.CRIT_CHANCE),

    # ── 暴击伤害 (additive) ──
    ModRule("S04_CritDamage", OutputField.AFFIX, condition="on_crit", label_zh="暴击伤害"),
    ModRule("X2_CritDamage", OutputField.AFFIX, condition="on_crit", label_zh="暴击伤害"),

    # ── 易伤伤害 (additive) ──
    ModRule("S04_Damage_to_Vulnerable", OutputField.AFFIX, condition="on_vulnerable", label_zh="易伤伤害"),
    ModRule("X2_Damage_to_Vulnerable", OutputField.AFFIX, condition="on_vulnerable", label_zh="易伤伤害"),

    # ── 压制伤害 (additive) ──
    ModRule("S04_Damage_to_Overpower", OutputField.AFFIX, condition="on_overpower", label_zh="压制伤害"),
    ModRule("X2_Damage_to_Overpower", OutputField.AFFIX, condition="on_overpower", label_zh="压制伤害"),

    # ── 通用增伤 (additive) ──
    ModRule("S04_Damage_All", OutputField.AFFIX, condition="always", label_zh="全伤害"),
    ModRule("X2_Damage_All", OutputField.AFFIX, condition="always", label_zh="全伤害"),
    ModRule("S04_Damage_DoT", OutputField.AFFIX, condition="always", label_zh="持续伤害"),

    # ── Tempered 增伤 (additive) ──
    ModRule("Tempered_Damage", OutputField.AFFIX, condition="always", label_zh="淬炼增伤"),

    # ── 生命 ──
    ModRule("S04_Life", OutputField.MAX_LIFE),
    ModRule("X2_Life", OutputField.MAX_LIFE),
    ModRule("Tempered_Generic_LifeMax", OutputField.MAX_LIFE),

    # ── 攻速 ──
    ModRule("S04_AttackSpeed", OutputField.ATTACK_SPEED),
    ModRule("Tempered_Generic_AttackSpeed", OutputField.ATTACK_SPEED),

    # ── 防御/工具 (忽略) ──
    ModRule("S04_Armor", OutputField.IGNORE),
    ModRule("X2_Armor", OutputField.IGNORE),
    ModRule("Tempered_Generic_Armor", OutputField.IGNORE),
    ModRule("S04_Resistance", OutputField.IGNORE),
    ModRule("Tempered_Generic_Resistance", OutputField.IGNORE),
    ModRule("S04_Movement_Speed", OutputField.IGNORE),
    ModRule("UNIQUE_Movement_Speed", OutputField.IGNORE),
    ModRule("S04_Resource", OutputField.IGNORE),
    ModRule("S04_DamageReduction", OutputField.IGNORE),
    ModRule("S04_SkillRankBonus", OutputField.IGNORE),
    ModRule("X2_SkillRankBonus", OutputField.IGNORE),
    ModRule("X1_SkillRankBonus", OutputField.IGNORE),
    ModRule("X2_Transfiguration_SkillRankBonus", OutputField.IGNORE),
    ModRule("Tempered_PassiveRankBonus", OutputField.IGNORE),
    ModRule("Tempered_Fortify", OutputField.IGNORE),
    ModRule("Tempered_CDR", OutputField.IGNORE),
    ModRule("Tempered_Size", OutputField.IGNORE),
    ModRule("Tempered_Duration", OutputField.IGNORE),
    ModRule("Tempered_Projectiles", OutputField.IGNORE),
    ModRule("Tempered_Resource", OutputField.IGNORE),
    ModRule("Tempered_Hit", OutputField.IGNORE),
    ModRule("Tempered_Double", OutputField.IGNORE),
    ModRule("Tempered_Special", OutputField.IGNORE),
    ModRule("Tempered_Offensive", OutputField.IGNORE),
]


def classify_mod(mod_name: str) -> ModRule | None:
    """返回匹配的 ModRule，无匹配返回 None。"""
    for rule in MOD_RULES:
        if mod_name.startswith(rule.prefix):
            return rule
    return None


# ── 职业名映射 ──
CLASS_NAME_MAP: dict[str, CharacterClass] = {
    "Barbarian": CharacterClass.BARBARIAN,
    "Sorcerer": CharacterClass.SORCERER,
    "Necromancer": CharacterClass.NECROMANCER,
    "Rogue": CharacterClass.ROGUE,
    "Druid": CharacterClass.DRUID,
    "Spiritborn": CharacterClass.SPIRITBORN,
}

# ── 装备位映射 ──
SLOT_NAMES: dict[str, str] = {
    "0": "头盔", "1": "胸甲", "2": "手套", "3": "裤子", "4": "靴子",
    "5": "武器", "8": "护符", "9": "戒指1", "10": "戒指2",
}

# ── 武器基础白字估算 (IP900，双手) ──
WEAPON_DEFAULTS: dict[str, tuple[float, float]] = {
    # 双手武器
    "2H": (4500, 5500),
    "2HScythe": (4500, 5500),
    "2HSword": (4700, 5700),
    "2HAxe": (4800, 5600),
    "2HMace": (4900, 5100),
    "2HStaff": (4300, 5300),
    "2HBow": (4200, 5200),
    "2HCrossbow": (4600, 5400),
    "2HPolearm": (4600, 5400),
    # 单手武器
    "1H": (2200, 2900),
    "Wand": (2100, 2700),
    "Dagger": (2000, 2600),
    "Sword": (2300, 2900),
    "Axe": (2400, 2800),
    "Mace": (2500, 2700),
    "Focus": (1800, 2400),
    "Shield": (1800, 2400),
    "Totem": (1800, 2400),
}

# D4 基础暴率
BASE_CRIT_CHANCE = 0.05
# D4 基础压制率
BASE_OVERpower_CHANCE = 0.03
# 默认易伤覆盖率（玩法假设）
DEFAULT_VULNERABLE_UPTIME = 0.60
# 默认命中频率（无动画数据的假设值）
DEFAULT_HITS_PER_SECOND = 1.0
# 巅峰盘 statist 估算值 (每板约 120 主属性)
PARAGON_STAT_PER_BOARD = 120.0
