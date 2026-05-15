"""Web schema 与 Pydantic 模型（响应序列化用）。
请求侧用 form data 直接解析，不用 Pydantic（避免 multipart 嵌套数组的复杂性）。
"""
from pydantic import BaseModel


class BranchOut(BaseModel):
    crit: bool
    vulnerable: bool
    overpower: bool
    probability: float
    additive_total: float
    global_product: float
    per_hit_damage: float
    weighted_damage: float


class CalculateResponse(BaseModel):
    dps: float
    expected_hit: float
    base_damage: float
    main_stat_multiplier: float
    branches: list[BranchOut]
