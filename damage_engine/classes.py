from damage_engine.types import CharacterClass, ClassMeta

# S13 默认值，用户表单可覆盖。系数 0.001 = 0.1%/点（D4 通用近似）。
# Base Life 为等级 100 估算值，未经精确数据包验证。
CLASSES: dict[CharacterClass, ClassMeta] = {
    CharacterClass.BARBARIAN:   ClassMeta(CharacterClass.BARBARIAN,   "strength",     0.001, 9000.0),
    CharacterClass.SORCERER:    ClassMeta(CharacterClass.SORCERER,    "intelligence", 0.001, 7000.0),
    CharacterClass.NECROMANCER: ClassMeta(CharacterClass.NECROMANCER, "intelligence", 0.001, 7500.0),
    CharacterClass.ROGUE:       ClassMeta(CharacterClass.ROGUE,       "dexterity",    0.001, 7500.0),
    CharacterClass.DRUID:       ClassMeta(CharacterClass.DRUID,       "willpower",    0.001, 8500.0),
    CharacterClass.SPIRITBORN:  ClassMeta(CharacterClass.SPIRITBORN,  "willpower",    0.001, 8000.0),
}


def get_class(name: str | CharacterClass) -> ClassMeta:
    key = CharacterClass(name) if isinstance(name, str) else name
    return CLASSES[key]
