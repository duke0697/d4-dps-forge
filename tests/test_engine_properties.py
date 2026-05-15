"""属性测试：用 hypothesis 验证不变量。"""
from hypothesis import given, settings
from hypothesis import strategies as st

from damage_engine import calculate
from damage_engine.classes import get_class
from damage_engine.types import (
    Affix, DamageRequest, GlobalMultiplier, SkillInput, Weapon,
)

prob = st.floats(min_value=0.0, max_value=1.0)
nonneg = st.floats(min_value=0.0, max_value=10000.0, allow_nan=False, allow_infinity=False)
pct_dec = st.floats(min_value=0.0, max_value=10.0, allow_nan=False, allow_infinity=False)


@st.composite
def damage_requests(draw):
    wmin = draw(nonneg)
    wmax = wmin + draw(nonneg)
    weapon = Weapon(min_damage=wmin, max_damage=wmax)
    affixes = tuple(
        Affix(label=f"a{i}", value=draw(pct_dec))
        for i in range(draw(st.integers(min_value=0, max_value=5)))
    )
    globals_ = tuple(
        GlobalMultiplier(label=f"g{i}", value=draw(pct_dec))
        for i in range(draw(st.integers(min_value=0, max_value=5)))
    )
    return DamageRequest(
        class_meta=get_class("barbarian"),
        main_stat=draw(nonneg),
        weapon=weapon,
        skill=SkillInput(
            name="X",
            skill_percent=draw(st.floats(min_value=0.01, max_value=10.0)),
            hits_per_second=draw(st.floats(min_value=0.01, max_value=10.0)),
        ),
        affixes=affixes,
        globals=globals_,
        crit_chance=draw(prob),
        vulnerable_uptime=draw(prob),
        overpower_chance=draw(prob),
    )


@given(damage_requests())
@settings(max_examples=200, deadline=None)
def test_dps_nonnegative(req):
    r = calculate(req)
    assert r.dps >= 0
    assert r.expected_hit >= 0


@given(damage_requests())
@settings(max_examples=200, deadline=None)
def test_branch_probabilities_sum_to_one(req):
    r = calculate(req)
    total = sum(b.probability for b in r.branches)
    assert abs(total - 1.0) < 1e-9


@given(damage_requests())
@settings(max_examples=100, deadline=None)
def test_globals_commutative(req):
    r1 = calculate(req)
    reversed_globals = tuple(reversed(req.globals))
    req2 = DamageRequest(**{**req.__dict__, "globals": reversed_globals})
    r2 = calculate(req2)
    assert r1.dps == r2.dps or abs(r1.dps - r2.dps) < max(abs(r1.dps), 1.0) * 1e-9


@given(damage_requests())
@settings(max_examples=100, deadline=None)
def test_affixes_order_independent(req):
    r1 = calculate(req)
    reversed_affixes = tuple(reversed(req.affixes))
    req2 = DamageRequest(**{**req.__dict__, "affixes": reversed_affixes})
    r2 = calculate(req2)
    assert abs(r1.dps - r2.dps) < 1e-6


@given(damage_requests())
@settings(max_examples=100, deadline=None)
def test_higher_skill_pct_means_higher_or_equal_dps(req):
    r1 = calculate(req)
    boosted_skill = SkillInput(
        name=req.skill.name,
        skill_percent=req.skill.skill_percent * 2.0,
        hits_per_second=req.skill.hits_per_second,
        damage_kind=req.skill.damage_kind,
    )
    req2 = DamageRequest(**{**req.__dict__, "skill": boosted_skill})
    r2 = calculate(req2)
    assert r2.dps >= r1.dps - 1e-9
