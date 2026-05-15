from fastapi.testclient import TestClient

from web.app import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_index_renders_form():
    r = client.get("/")
    assert r.status_code == 200
    assert "DPS 计算器" in r.text
    assert 'name="class"' in r.text
    assert 'name="affix_label[]"' in r.text


def test_calculate_minimal_post():
    payload = {
        "class": "barbarian",
        "main_stat": "1000",
        "weapon_min": "4500",
        "weapon_max": "5500",
        "skill_name": "HotA",
        "skill_percent": "180",
        "hits_per_second": "1.2",
        "skill_kind": "direct",
        "crit_chance": "60",
        "vulnerable_uptime": "70",
        "overpower_chance": "5",
        "attack_speed_multiplier": "1.15",
        "op_current_life_pct": "100",
        "op_max_life": "27000",
        "op_base_life": "9000",
        "op_current_fortify": "9000",
    }
    r = client.post("/calculate", data=payload)
    assert r.status_code == 200
    assert "DPS" in r.text
    assert "分支细目" in r.text


def test_calculate_with_affixes_and_globals():
    payload = {
        "class": "sorcerer", "main_stat": "1000",
        "weapon_min": "1000", "weapon_max": "2000",
        "skill_name": "Fireball", "skill_percent": "200",
        "hits_per_second": "1.0", "skill_kind": "direct",
        "affix_label[]": ["Crit Damage", "Vuln Damage", ""],
        "affix_value[]": ["60", "40", ""],
        "affix_condition[]": ["on_crit", "on_vulnerable", "always"],
        "global_label[]": ["Aspect", "", ""],
        "global_value[]": ["30", "", ""],
        "crit_chance": "100", "vulnerable_uptime": "100", "overpower_chance": "0",
        "attack_speed_multiplier": "1.0",
    }
    r = client.post("/calculate", data=payload)
    assert r.status_code == 200
    # golden case 2 expectation: 28080
    assert "28,080" in r.text


def test_calculate_invalid_returns_400():
    payload = {
        "class": "barbarian",
        "main_stat": "-1",  # negative invalid
        "weapon_min": "100", "weapon_max": "200",
        "skill_name": "X", "skill_percent": "100",
        "hits_per_second": "1", "skill_kind": "direct",
        "crit_chance": "0", "vulnerable_uptime": "0", "overpower_chance": "0",
        "attack_speed_multiplier": "1",
    }
    r = client.post("/calculate", data=payload)
    assert r.status_code == 400
    assert "main_stat" in r.text or "non-negative" in r.text


def test_global_condition_alignment_only_second_row_constrained():
    """Regression: previously checkbox-based encoding misaligned conditions
    when only later rows had constraints. Now uses single-condition select."""
    payload = {
        "class": "barbarian", "main_stat": "0",
        "weapon_min": "1000", "weapon_max": "1000",
        "skill_name": "X", "skill_percent": "100",
        "hits_per_second": "1.0", "skill_kind": "direct",
        "global_label[]": ["AlwaysAspect", "OnlyOnVuln"],
        "global_value[]": ["50", "100"],
        "global_condition[]": ["", "vuln"],   # only row 2 requires vuln
        "crit_chance": "0", "vulnerable_uptime": "0", "overpower_chance": "0",
        "attack_speed_multiplier": "1",
    }
    r = client.post("/calculate", data=payload)
    assert r.status_code == 200
    # vuln_uptime=0 → OnlyOnVuln must NOT apply
    # Expected: 1000 × 1.0 × 1.0 × 1.5 = 1500 (only AlwaysAspect 50% applies)
    assert "1,500" in r.text


def test_skill_percent_nan_rejected():
    payload = {
        "class": "barbarian", "main_stat": "0",
        "weapon_min": "100", "weapon_max": "200",
        "skill_name": "X", "skill_percent": "nan",
        "hits_per_second": "1", "skill_kind": "direct",
        "crit_chance": "0", "vulnerable_uptime": "0", "overpower_chance": "0",
        "attack_speed_multiplier": "1",
    }
    r = client.post("/calculate", data=payload)
    assert r.status_code == 400
