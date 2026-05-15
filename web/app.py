"""FastAPI 应用：表单 → 计算 → 结果页。"""
import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from damage_engine import calculate, extract_bd_id, import_from_d2core
from damage_engine.classes import CLASSES
from damage_engine.types import AdditiveCondition, CharacterClass
from web.form_parser import parse_form

_BASE = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(_BASE / "templates"))

app = FastAPI(title="D4 DPS 计算器", version="0.1.0")
app.mount("/static", StaticFiles(directory=str(_BASE / "static")), name="static")


# zh-CN 展示标签映射；option/select 的 value 仍为 enum 原值以兼容 form_parser
_CLASS_LABELS = {
    "barbarian": "野蛮人",
    "sorcerer": "法师",
    "necromancer": "死灵法师",
    "rogue": "游侠",
    "druid": "德鲁伊",
    "spiritborn": "灵生者",
}
_CONDITION_LABELS = {
    "always": "始终",
    "on_crit": "仅暴击时",
    "on_vulnerable": "仅易伤时",
    "on_overpower": "仅压制时",
}
_SKILL_KIND_LABELS = {
    "direct": "直接伤害",
    "dot": "持续伤害 (DoT)",
    "channeled": "引导技能",
}
_MAIN_STAT_LABELS = {
    "strength": "力量",
    "intelligence": "智力",
    "dexterity": "敏捷",
    "willpower": "意志",
}


def _class_meta_json() -> str:
    """注入到前端 JS，用于职业切换自动填充（main_stat 走中文显示名）。"""
    return json.dumps({
        c.value: {
            "main_stat": _MAIN_STAT_LABELS.get(meta.main_stat, meta.main_stat),
            "base_life": meta.base_life_default_lvl100,
        }
        for c, meta in CLASSES.items()
    })


def _form_context() -> dict:
    return {
        "classes": [(c.value, _CLASS_LABELS[c.value]) for c in CharacterClass],
        "conditions": [(c.value, _CONDITION_LABELS[c.value]) for c in AdditiveCondition],
        "skill_kinds": [(k, _SKILL_KIND_LABELS[k]) for k in ("direct", "dot", "channeled")],
        "class_meta_json": _class_meta_json(),
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(
        request, "form.html",
        {**_form_context(), "errors": {}},
    )


@app.post("/calculate", response_class=HTMLResponse)
async def calculate_endpoint(request: Request):
    form = await request.form()
    try:
        req = parse_form(form)
    except (ValueError, KeyError) as e:
        return templates.TemplateResponse(
            request, "form.html",
            {**_form_context(),
             "errors": {"_global": str(e)}, "form_data": dict(form)},
            status_code=400,
        )
    result = calculate(req)
    return templates.TemplateResponse(
        request, "result.html",
        {"result": result, "request_obj": req},
    )


@app.post("/api/import-from-url")
async def api_import_from_url(request: Request):
    """从 d2core URL 导入 build，返回中间 JSON 以供前端填表。"""
    body = await request.json()
    url = body.get("url", "")
    variant = int(body.get("variant", 0))
    if not url:
        return JSONResponse({"error": "Missing url"}, status_code=400)
    try:
        bd_id = extract_bd_id(url)
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)

    # 先 fetch 获取变体列表
    try:
        from damage_engine.d2core_importer import fetch_build
        build = fetch_build(bd_id)
    except Exception as e:
        return JSONResponse({"error": f"Fetch failed: {e}"}, status_code=500)

    variant_names = [v.get("name", f"变体 {i+1}") for i, v in enumerate(build.get("variants", []))]

    result = import_from_d2core(bd_id, variant_index=variant)
    return {
        "bd_id": bd_id,
        "variants": variant_names,
        "variant_index": variant,
        "intermediate": result.intermediate_dict,
        "warnings": [{"field": w.field, "message": w.message, "severity": w.severity} for w in result.warnings],
    }
