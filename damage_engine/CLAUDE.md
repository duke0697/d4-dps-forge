[根目录](../CLAUDE.md) > **damage_engine**

# damage_engine — 纯函数伤害引擎

## 模块职责

D4 S13 单技能伤害公式的纯函数实现。零副作用、零 I/O、零外部依赖（仅标准库）。被 `cli.py` 与 `web/` 共同消费。

设计源：[`.claude/plan/d4-dps-calculator.md`](../.claude/plan/d4-dps-calculator.md)

## 入口与公开 API

[`__init__.py`](./__init__.py) 导出三类符号：

| 类别 | 符号 |
|---|---|
| 枚举 | `CharacterClass`, `AdditiveCondition`, `SkillDamageKind` |
| 数据类 | `ClassMeta`, `Weapon`, `SkillInput`, `Affix`, `GlobalMultiplier`, `OverpowerInputs`, `DamageRequest`, `BranchResult`, `DamageResult` |
| 函数 | `calculate(req: DamageRequest) -> DamageResult`、`get_class(name) -> ClassMeta`、常量 `CLASSES` |

调用入口仅 `calculate`。`build_request`（在 `normalize.py`）面向上游做百分点归一化与边界校验，不在 `__init__` 暴露但被 `cli.py` 与 `web/form_parser.py` 直接 import。

## 内部依赖图

```
types.py        ← 全部 dataclass / Enum，无依赖
classes.py      ← types
formulas.py     ← types               (base / mainstat / additive / globals 4 个独立函数)
overpower.py    ← types                (op [x] 系数 + 加法贡献)
normalize.py    ← types                (百分点 → decimal、边界校验、build_request)
engine.py       ← types + formulas + overpower    (calculate 入口)
__init__.py     ← types + classes + engine
```

## 7 乘区分桶（独立）

| 乘区 | 实现 | 性质 |
|---|---|---|
| Base | `formulas.base_damage` | `weapon.avg × skill_percent` |
| MainStat | `formulas.main_stat_multiplier` | `1 + coef × stat` |
| Additive | `formulas.additive_for_branch` | 一个大桶 `1 + Σ[+]%`（按分支条件筛选） |
| Vulnerable | `engine._VULN_BASELINE = 1.20` | 条件 [x]，仅 vuln 分支 |
| Critical | `engine._CRIT_BASELINE = 1.50` | 条件 [x]，仅 crit 分支 |
| Globals | `formulas.globals_for_branch` | 多个 `1+v` 各自相乘 |
| Overpower | `overpower.py` | 系数 `1 + 0.5×life%` + 加法贡献进 additive 桶 |

OP 加法贡献（[`overpower.py`](./overpower.py)，D4 S13 验证公式）：

```
fortify_factor   = 1 + Fortify / BaseLife
bonus_life_factor = max(0, MaxLife - BaseLife) / BaseLife
op_additive_bonus = fortify_factor × bonus_life_factor
```

## 8 分支枚举（[`engine.py`](./engine.py)）

`calculate` 在 `_allowed_branches(kind)` 决定笛卡尔积 `crit × vuln × op`：

| `damage_kind` | crit | vuln | op | 分支数 |
|---|---|---|---|---|
| `direct` | F/T | F/T | F/T | 8 |
| `channeled` | F/T | F/T | F | 4 |
| `dot` | F | F/T | F | 2 |

每分支：
1. 概率 `p_c × p_v × p_o`（受限分支不重新归一化，被裁剪的概率维度直接置 0）
2. additive 桶按 `condition` 过滤词缀；OP 分支额外加 `overpower_additive_bonus`
3. globals 乘积按 `requires_*` 过滤；`is_crit` / `is_vuln` / `is_op` 各自乘上对应 baseline / OP 系数
4. `per_hit = base × ms × (1 + add) × global_product`，`weighted = per_hit × prob`

最终：`expected_hit = Σ weighted`，`dps = expected_hit × hits_per_second × attack_speed_multiplier`。

## 输入归一化（[`normalize.py`](./normalize.py)）

`build_request(...)` 是上游必经入口：
- `pct_to_decimal(60)` → `0.60`，启发式 `>1` 视为百分点
- 概率字段 `_clamp01` 验证 `[0, 1]`，否则 `ValueError`
- 非概率数值 `_check_nonneg_finite`（拒 NaN/Inf/负值）
- 词缀/全局 raw dict → 不可变 tuple；空 label 行被丢弃

## 职业元数据（[`classes.py`](./classes.py)）

6 职业 `ClassMeta`：主属性 + `coef=0.001`（0.1%/点）+ `base_life_default_lvl100`（估算值，用户可在表单覆盖）。

> Base Life 默认值未经数据包精确验证，是 P1 已知近似项。

## 不变量（属性测试守护）

由 [`tests/test_engine_properties.py`](../tests/test_engine_properties.py) 验证：
- `Σ branch.probability == 1.0`（在允许分支集内）
- `dps ≥ 0`、`expected_hit ≥ 0`
- 加倍 weapon damage → expected_hit 加倍（base 线性）
- 加倍任一 global `(1+v)` → expected_hit 加倍

## 相关文件清单

| 文件 | 用途 |
|---|---|
| [`__init__.py`](./__init__.py) | 公开 API |
| [`types.py`](./types.py) | dataclass + Enum |
| [`classes.py`](./classes.py) | 6 职业元数据 |
| [`formulas.py`](./formulas.py) | base / mainstat / additive / globals |
| [`overpower.py`](./overpower.py) | OP [x] 系数 + 加法贡献 |
| [`normalize.py`](./normalize.py) | 百分点归一化 + `build_request` |
| [`engine.py`](./engine.py) | `calculate` 主流程 + 分支枚举 |

## FAQ

**Q: 为什么 `BranchResult` 用 `frozen=True`？**
A: 引擎全程不可变；上游若需变更（如序列化覆写），用 `dataclasses.replace` 显式生成新实例。

**Q: 新增乘区怎么接？**
A: 1) 决定它属于 additive 桶还是独立 [x]；2) 若是新分支维度，扩 `_allowed_branches` 与 `BranchResult` 字段；3) 必须先写 golden case 再改 `engine.py`。

**Q: 为什么不用 numpy/symbolic？**
A: 8 分支 × 几个浮点乘法，纯 Python 已 < 1ms。引入 numpy 会牺牲可调试性与 dataclass frozen 语义。

## 变更记录

| 日期 | 摘要 |
|---|---|
| 2026-05-03 | 初始化模块文档 |
