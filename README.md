# D4 S13 单技能 DPS 计算器

P1 范围：单技能伤害与 DPS 期望值计算。手动输入装备词缀 / 天赋 / Paragon。
赛季基准：Diablo 4 Season 13。

## 安装

```bash
python -m pip install -e .[dev]
```

## CLI

```bash
python cli.py calc --input fixtures/sample.yaml          # 美化输出
python cli.py calc --input fixtures/sample.yaml --json   # JSON 输出
python cli.py serve --port 8000                          # 启动 Web
```

## Web

```bash
python -m uvicorn web.app:app --reload --port 8000
# 浏览器 http://127.0.0.1:8000
```

端点：
- `GET /` 表单
- `POST /calculate` 计算并展示结果
- `GET /health` 探活

## 测试

```bash
python -m pytest                  # 含覆盖率
python -m pytest --no-cov -v      # 详细模式
```

## 公式（D4 S13 验证）

```
Final = Base × MainStat × (1 + AdditiveBucket) × ∏Globals[x] × E[CritFactor] × E[VulnFactor] × E[OPFactor]
DPS   = E[Hit] × HitsPerSecond × AttackSpeedMultiplier
```

7 个独立乘区：

| 乘区 | 类型 | 基线 |
|------|------|------|
| Base | `avg(weapon) × skill%` | - |
| MainStat | `1 + coef × stat` | - |
| Additive | 一个大桶 `1 + Σ[+]%` | 线性 |
| Vulnerable | 条件 [x]（Vuln 时） | ×1.20 |
| Critical | 条件 [x]（暴击时） | ×1.50 |
| Globals | 多个独立 [x] | 各自相乘 |
| Overpower | 条件 [x] + 加法 | ×1.50 系数 + 加法 |

OP 加法贡献：`(1 + Fortify/BaseLife) × (MaxLife - BaseLife) / BaseLife`

引擎枚举 `crit × vuln × op` 笛卡尔积分支（最多 8 分支），每个分支独立算 additive 桶，加权求期望。
DoT 跳过 crit/op；Channeled 跳过 op。

## 输入约定

- **表单/YAML 收百分点**（60 表示 60%），引擎内部用 decimal（0.60）
- 边界归一化在 `damage_engine/normalize.py` 完成
- `+CritDmg% / +VulnDmg% / +OPDmg%` 通过 `condition: on_crit / on_vulnerable / on_overpower` 标记，仅在对应分支进入 additive 桶

### YAML 字段示例

```yaml
class: barbarian            # 6 选 1
main_stat: 1500
weapon: { min: 4500, max: 5500 }
skill:
  name: HotA
  percent: 180              # 百分点
  hits_per_second: 1.2
  kind: direct              # direct | dot | channeled
affixes:
  - { label: "Crit Damage",   value: 60, condition: on_crit }
  - { label: "Damage to Close", value: 45, condition: always }
globals:
  - { label: "Aspect of Berserk Ripping", value: 30 }
  - { label: "Aspect Vuln-only",          value: 25, requires_vulnerable: true }
crit_chance: 60
vulnerable_uptime: 70
overpower_chance: 5
overpower:
  current_life_pct: 100
  max_life: 27000
  base_life: 9000
  current_fortify: 9000
attack_speed_multiplier: 1.15
```

## 项目结构

```
damage_engine/        纯函数引擎（types/classes/normalize/overpower/formulas/engine）
cli.py                CLI 入口（typer）
fixtures/             示例 YAML
web/
  app.py              FastAPI 应用
  form_parser.py      HTML 表单 → DamageRequest
  schemas.py          Pydantic 响应模型
  templates/          Jinja2（base / form / result）
  static/             CSS / JS
tests/                pytest + hypothesis（54 测试，97% 覆盖率）
.claude/plan/         实施计划归档
```

## 已知局限（P1 范围内）

- **概率独立性假设**：crit / vuln / op 视为独立事件。"必爆"机制（如 Heartseeker）需用户手填等效 crit_chance
- **Base Life 默认值**为估算（参见 `damage_engine/classes.py`），用户可在表单覆盖
- **DoT 与 Channeled** 不暴击/不 OP（强制裁剪分支）
- **不考虑怪物防御层**（输出裸伤害，无 DR / 抗性）

## P2-P4 显式排除

build 对比 / BIS 推荐 / 战斗模拟 / OCR / 第三方 API / 存档解析 — 不在本 P1 实现。
