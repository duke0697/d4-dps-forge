[根目录](../CLAUDE.md) > **web**

# web — FastAPI 表单计算器

## 模块职责

提供浏览器端单技能 build 输入与结果展示。**不含业务逻辑**：所有计算委托给 `damage_engine.calculate`。

## 入口与启动

```bash
python -m uvicorn web.app:app --reload --port 8000
# 或经 CLI：
python cli.py serve --port 8000
```

ASGI app 定义于 [`app.py`](./app.py)：`app = FastAPI(title="D4 DPS Calculator", version="0.1.0")`。

## 路由

| 方法 | 路径 | 用途 | 处理函数 |
|---|---|---|---|
| GET | `/` | 渲染输入表单 | `index` → `form.html` |
| POST | `/calculate` | 解析表单 + 计算 + 渲染结果 | `calculate_endpoint` → `result.html`（失败时回 `form.html` + `errors`，HTTP 400） |
| GET | `/health` | 探活，返回 `{"status":"ok"}` | `health` |
| `/static/*` | — | 静态资源（CSS/JS） | `StaticFiles` 挂载 |

错误处理：`parse_form` 抛出的 `ValueError` / `KeyError` 被捕获，回填 `form_data` 并以 `errors._global` 在表单页展示。

## 模板继承（[`templates/`](./templates/)）

```
base.html  ── 公共 head + header + body 布局，定义 {% block title/content/footer %}
  ├── form.html    ── extends base，content = 输入表单；footer 注入 class_meta JSON
  └── result.html  ── extends base，覆盖 title；content = DPS 摘要 + 8 分支表
```

无 `{% include %}` 嵌套；保持两层继承的简单结构。

## 表单解析（[`form_parser.py`](./form_parser.py)）

`parse_form(form: FormData) -> DamageRequest`：
- 单值字段经 `_f` / `_s` 取值与默认值
- 变长行（词缀 / 全局乘区）用 `getlist("affix_label[]")` 等三个并行数组，按 index zip
- 全局乘区的 `requires_*` 编码为 `crit+vuln+op` 字符串（前端用 `+` 连接），后端拆字符串集合
- 空 label / 空 value 行视作占位丢弃
- 调用 `damage_engine.normalize.build_request` 完成百分点归一化与校验（**不重复实现校验**）

## Schemas（[`schemas.py`](./schemas.py)）

`BranchOut` / `CalculateResponse` Pydantic 模型仅用于潜在的 JSON 响应序列化。**当前路由不返回 JSON**，模型为预留扩展。请求侧故意不用 Pydantic（避免 multipart 嵌套数组的复杂性，直接用 starlette `FormData`）。

## 静态资源（[`static/`](./static/)）

| 文件 | 用途 |
|---|---|
| `style.css` | 原生 CSS，无框架 |
| `app.js` | 表单交互（添加/删除词缀行、职业切换自动填充 base_life） |

`app.py::_class_meta_json()` 把 6 职业的 `main_stat` 与 `base_life_default_lvl100` 序列化进 `form.html` footer 的 `<script>`，供 `app.js` 在职业切换时读取。

## 关键依赖

- `fastapi>=0.115`、`jinja2>=3.1`、`python-multipart>=0.0.12`、`uvicorn[standard]>=0.32`
- 测试用 `httpx>=0.27`（`TestClient`）

## 测试与质量

集成测试：[`tests/test_web.py`](../tests/test_web.py)（7 个用例，`TestClient`）覆盖 `/health`、`/`、`/calculate` 成功与校验失败路径。

> 注意：`pyproject.toml` 中 `[tool.coverage.run] omit = ["web/*", ...]`，web 层不计入引擎覆盖率指标，由集成测试守护行为正确性。

## FAQ

**Q: 为什么 POST 失败回 400 而不是重定向？**
A: 保留用户已填字段（`form_data` 注入模板），避免重新输入。

**Q: 为什么 globals 的条件用 `crit+vuln+op` 字符串？**
A: HTML `<select>` 单值，但条件可叠加；用分隔符字符串是最低复杂度方案。后端在 `form_parser.py` 单点解析。

## 相关文件清单

| 文件 | 用途 |
|---|---|
| [`app.py`](./app.py) | FastAPI 应用 + 3 路由 |
| [`form_parser.py`](./form_parser.py) | FormData → DamageRequest |
| [`schemas.py`](./schemas.py) | Pydantic 响应模型（预留） |
| [`templates/base.html`](./templates/base.html) | 布局基板 |
| [`templates/form.html`](./templates/form.html) | 输入表单 |
| [`templates/result.html`](./templates/result.html) | 结果展示 |
| [`static/style.css`](./static/style.css) | 样式 |
| [`static/app.js`](./static/app.js) | 表单交互 |

## 变更记录

| 日期 | 摘要 |
|---|---|
| 2026-05-03 | 初始化模块文档 |
