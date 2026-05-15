[根目录](../CLAUDE.md) > **tests**

# tests — pytest + hypothesis 测试套件

## 模块职责

守护 `damage_engine` 公式正确性与 web 路由行为。共 **56 测试**，引擎行覆盖率 **97%**。

`pyproject.toml` 配置：`addopts = "-q --strict-markers --cov=damage_engine --cov-report=term-missing"`，`testpaths = ["tests"]`，覆盖率 `omit = ["tests/*", "web/*", "cli.py"]`。

## 运行

```bash
python -m pytest                  # 默认含覆盖率
python -m pytest --no-cov -v      # 详细模式（开发期最快迭代）
python -m pytest tests/test_engine_golden.py -v   # 单文件
```

## 测试类型分布

| 文件 | 用例数 | 类型 | 目标 |
|---|---|---|---|
| [`test_classes.py`](./test_classes.py) | 5 | 单元 | 6 职业元数据完整性、`get_class` 容错 |
| [`test_normalize.py`](./test_normalize.py) | 7 | 单元 | 百分点归一化、边界校验、build_request 异常路径 |
| [`test_overpower.py`](./test_overpower.py) | 8 | 单元 | OP [x] 系数 + 加法贡献公式 |
| [`test_formulas.py`](./test_formulas.py) | 11 | 单元 | base / mainstat / additive / globals 各乘区独立 |
| [`test_engine.py`](./test_engine.py) | 10 | 集成 | 8 分支枚举、DoT/Channeled 裁剪、概率归一 |
| [`test_engine_golden.py`](./test_engine_golden.py) | 3 | Golden | **手算 case，回归底线**（每个数值在文件头注释中推导） |
| [`test_engine_properties.py`](./test_engine_properties.py) | 5 | 属性 (hypothesis) | 不变量：概率和=1、weapon/global 线性性、非负 |
| [`test_web.py`](./test_web.py) | 7 | 集成 (TestClient) | `/health` / `/` / `/calculate` 成功与失败路径 |

合计 = 5+7+8+11+10+3+5+7 = **56**。

## 共享 Fixtures（[`conftest.py`](./conftest.py)）

| Fixture | 内容 |
|---|---|
| `barb_meta` | `get_class(BARBARIAN)` |
| `basic_weapon` | `Weapon(4500, 5500)` → avg 5000 |
| `basic_skill` | `SkillInput("Test", skill_percent=1.0, hits_per_second=1.0)` |
| `minimal_request` | 最小可计算的 `DamageRequest`（main_stat=0、无词缀、无概率） |

## Golden Cases 设计原则

[`test_engine_golden.py`](./test_engine_golden.py) 是引擎行为的**手算契约**：
- 每个测试 docstring 含完整推导链（base × mainstat × additive × globals × baselines）
- 改公式必须先改 golden case，否则 PR 无法合入
- 当前 3 case 覆盖：vanilla 无修饰 / 100% crit+vuln 全 buff / OP 加法贡献含 fortify

## 属性测试策略（[`test_engine_properties.py`](./test_engine_properties.py)）

`hypothesis` 策略：
- `prob = floats[0,1]`，`nonneg = floats[0,10000]`，`pct_dec = floats[0,10]`
- `damage_requests` 复合策略生成 `DamageRequest`（变长 affixes / globals）

守护的不变量：
1. 允许分支集内 `Σ probability == 1.0`（容差 1e-9）
2. `dps ≥ 0` 且为有限值
3. weapon damage 加倍 → `expected_hit` 加倍（线性）
4. 单个 global `(1+v)` 加倍 → `expected_hit` 加倍
5. 无修饰时 `expected_hit == base × mainstat`

## Web 集成测试（[`test_web.py`](./test_web.py)）

`fastapi.testclient.TestClient` + 直接 import `web.app:app`，无需启动 uvicorn。覆盖：
- `/health` 探活
- `GET /` 表单字段存在性（`name="class"`、`name="affix_label[]"`）
- `POST /calculate` 最小合法 payload
- 校验失败路径（缺字段 / 越界概率 / 非法 enum）

## 覆盖率缺口

`damage_engine` 行覆盖率 97%，未覆盖 ~3% 主要在：
- `normalize.py` 的部分 `ValueError` 分支（NaN/Inf 极端路径）
- `overpower.py` 的 `base_life <= 0` 提前返回（已有用例但分支数有限）

## FAQ

**Q: 为什么 `web/` 与 `cli.py` 不计入覆盖率？**
A: `pyproject.toml` 显式 `omit`。引擎是核心 IP，覆盖率只做引擎质量门禁；I/O 层由集成测试守护行为。

**Q: 添加新乘区时测试顺序？**
A: 1) 先写 golden case（手算）；2) 再写 unit test（单乘区独立）；3) 最后扩 hypothesis 不变量。

## 相关文件清单

| 文件 | 类型 |
|---|---|
| [`conftest.py`](./conftest.py) | 共享 fixtures |
| [`test_classes.py`](./test_classes.py) | 单元 |
| [`test_normalize.py`](./test_normalize.py) | 单元 |
| [`test_formulas.py`](./test_formulas.py) | 单元 |
| [`test_overpower.py`](./test_overpower.py) | 单元 |
| [`test_engine.py`](./test_engine.py) | 集成 |
| [`test_engine_golden.py`](./test_engine_golden.py) | Golden |
| [`test_engine_properties.py`](./test_engine_properties.py) | 属性 (hypothesis) |
| [`test_web.py`](./test_web.py) | Web 集成 |

## 变更记录

| 日期 | 摘要 |
|---|---|
| 2026-05-03 | 初始化模块文档 |
