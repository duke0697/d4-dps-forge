# anhei — D4 S13 单技能 DPS 计算器

> P1 范围：单技能伤害与 DPS 期望值。手动输入装备词缀 / 天赋 / Paragon。
> 设计权威源：[`.claude/plan/d4-dps-calculator.md`](./.claude/plan/d4-dps-calculator.md)（6 阶段实施计划归档）

## 项目定位

- **输入**：YAML build 文件 或 Web 表单（class / weapon / skill / affixes / globals / crit / vuln / op）
- **输出**：DPS、E[per-hit]、8 分支细目（crit×vuln×op 笛卡尔积）
- **不做**：build 对比 / BIS 推荐 / 战斗模拟 / OCR / 第三方 API（P2-P4 显式排除，见 [README](./README.md#p2-p4-显式排除)）

## 技术栈

| 层 | 选型 |
|---|---|
| 引擎 | Python 3.11+，纯函数 `dataclass(frozen=True)` |
| Web | FastAPI + Jinja2 + 原生 CSS/JS（无前端框架） |
| CLI | typer + PyYAML |
| 测试 | pytest + hypothesis + pytest-cov |

## 核心命令

```bash
python -m pip install -e .[dev]                    # 安装开发依赖
python -m pytest                                   # 56 测试 + 覆盖率
python cli.py calc --input fixtures/sample.yaml    # CLI 美化输出
python cli.py calc --input fixtures/sample.yaml --json
python cli.py serve --port 8000                    # 启动 Web
python -m uvicorn web.app:app --reload             # 直接 uvicorn
```

## 模块依赖图

```mermaid
graph TD
    Root["(根) anhei"] --> DE["damage_engine/"]
    Root --> Web["web/"]
    Root --> Tests["tests/"]
    Root --> CLI["cli.py"]
    Root --> Fixtures["fixtures/"]
    Root --> Plan[".claude/plan/"]

    CLI --> DE
    Web --> DE
    Tests --> DE
    Tests --> Web
    CLI --> Fixtures

    click DE "./damage_engine/CLAUDE.md" "纯函数引擎"
    click Web "./web/CLAUDE.md" "FastAPI 应用"
    click Tests "./tests/CLAUDE.md" "测试套件"
    click Plan "./.claude/plan/d4-dps-calculator.md" "实施计划归档"
```

`damage_engine` 是唯一被依赖方，无反向依赖；`cli.py` 与 `web/` 是平行入口。

## 模块索引

| 模块 | 职责 | 文档 |
|---|---|---|
| `damage_engine/` | 7 乘区分桶、8 分支枚举、纯函数公式 | [CLAUDE.md](./damage_engine/CLAUDE.md) |
| `web/` | FastAPI 路由 + Jinja2 模板 + 表单解析 | [CLAUDE.md](./web/CLAUDE.md) |
| `tests/` | 单元 / golden / hypothesis / web 集成 | [CLAUDE.md](./tests/CLAUDE.md) |
| `cli.py` | typer 入口（`calc` / `serve`） | 见本节 |
| `fixtures/sample.yaml` | 示例 build（YAML schema 见 README） | — |

`cli.py` 仅 ~120 行，结构平直：`_load_request`（YAML → DamageRequest 经 `normalize.build_request`）、`_print_pretty`、`_result_to_dict`、两个 typer 命令 `calc` / `serve`。

## 关键约定

- **百分点 vs decimal**：表单/YAML 收百分点（60 = 60%），引擎吃 decimal（0.60）。归一化在 `damage_engine/normalize.py` 单点完成。
- **条件词缀**：`+CritDmg% / +VulnDmg% / +OPDmg%` 用 `condition: on_crit / on_vulnerable / on_overpower`，仅在对应分支进入 additive 桶。
- **DoT / Channeled 裁剪**：DoT 跳过 crit + op；Channeled 跳过 op。分支数从 8 缩减为 2 / 4。
- **概率独立性假设**：crit / vuln / op 视为独立事件。"必爆"等机制需用户手填等效 crit_chance。

## 已知局限

详见 [README §已知局限](./README.md#已知局限p1-范围内)：概率独立、Base Life 估算、不计怪物防御层。

## 测试与覆盖率

- 56 测试 / `damage_engine` 行覆盖率 97%
- `pyproject.toml` 配置 `--cov=damage_engine`，`web/` 与 `cli.py` 不计入覆盖
- 测试矩阵详见 [`tests/CLAUDE.md`](./tests/CLAUDE.md)

## AI 使用指引

修改引擎前必读：
1. [`damage_engine/CLAUDE.md`](./damage_engine/CLAUDE.md) — 7 乘区与 8 分支语义
2. [`tests/test_engine_golden.py`](./tests/test_engine_golden.py) — 手算 case 是回归底线
3. [`.claude/plan/d4-dps-calculator.md`](./.claude/plan/d4-dps-calculator.md) — 设计决策与权衡

修改原则：纯函数 + 不可变 dataclass + 单点归一化；新增乘区必须先扩 `BranchResult` 字段并补 golden case。

## 变更记录

| 日期 | 摘要 |
|---|---|
| 2026-05-03 | 初始化 CLAUDE.md 文档体系（根 + 3 模块） |
