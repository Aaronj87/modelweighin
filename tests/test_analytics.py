from modelweighin import analytics, db, demo


def _result(task_id, status="ok", score=None, passed=None, eval_type="exact",
            response="x", json_valid=None, cost=0.0, latency=100):
    return {"task_id": task_id, "status": status, "score": score, "passed": passed,
            "eval_type": eval_type, "response_text": response,
            "eval_detail": ({"json_valid": json_valid} if json_valid is not None else {}),
            "cost": cost, "latency_ms": latency, "prompt_tokens": 10, "completion_tokens": 5,
            "repeat_idx": 0}


def test_reliability_components_on_known_set():
    results = [
        _result(1, score=1.0, passed=1, response="a"),
        _result(1, score=0.0, passed=0, response="b"),  # same task, different answer
        _result(2, eval_type="instruction", score=1.0, passed=1),
        _result(3, eval_type="instruction", score=0.5, passed=0),
        _result(4, eval_type="json_schema", score=1.0, passed=1, json_valid=True),
        _result(5, eval_type="json_schema", score=0.0, passed=0, json_valid=False),
        _result(6, status="error", response=""),
        _result(7, status="timeout", response=""),
    ]
    rel = analytics.reliability_score(results)
    comps = rel["components"]
    assert comps["correctness"] == round(3.5 / 6, 4)
    assert comps["instruction_following"] == 0.5
    assert comps["json_validity"] == 0.5
    assert comps["no_errors"] == 0.875
    assert comps["no_timeouts"] == 0.875
    assert comps["consistency"] == 0.5
    expected = sum(comps[k] * rel["weights_used"][k] for k in comps) * 100
    assert abs(rel["score"] - round(expected, 1)) < 0.15


def test_reliability_empty_is_none():
    assert analytics.reliability_score([])["score"] is None


def test_selector_refuses_without_data(conn):
    from modelweighin import tasks_data
    tasks_data.seed_builtin(conn)
    out = analytics.smart_selector(conn, "Data extraction")
    assert out["recommendation"] is None
    assert "No measured results" in out["reason"]


def test_selector_and_router_from_demo(conn):
    demo.seed_demo(conn)
    # Cost-driven priorities on the simple extraction task: a free local
    # model with a perfect measured score must win.
    out = analytics.smart_selector(conn, "Data extraction",
                                   {"quality": 0.5, "cost": 0.5, "speed": 0.0}, simulated=True)
    assert out["recommendation"] is not None
    assert out["recommendation"]["provider_name"] == "Demo Local 8B"
    assert out["recommendation"]["location"] == "local"
    assert out["evidence"], "selector must return the evidence behind the pick"
    # On math, the small local model measurably fails while the cloud pro passes.
    math = analytics.smart_selector(conn, "Mathematical reasoning",
                                    {"quality": 1.0, "cost": 0.0, "speed": 0.0}, simulated=True)
    by_name = {e["provider_name"]: e for e in math["evidence"]}
    assert by_name["Demo Local 8B"]["avg_score"] == 0.0
    assert by_name["Demo Cloud Pro"]["avg_score"] == 1.0
    router = analytics.build_router(conn, simulated=True)
    assert router["simulated"] is True
    assert set(router["routes"]) == set(analytics.categories(conn))
    assert router["routes"]["Data extraction"]["provider"] == "Demo Local 8B"
    yaml_text = analytics.router_yaml(router)
    assert "routes:" in yaml_text and "Demo Local 8B" in yaml_text


def test_cost_simulator_projection():
    provider = {"name": "P", "model": "m", "location": "cloud", "price_in": 2.50, "price_out": 10.00}
    out = analytics.simulate_costs(provider, 1000, 1_000_000, 500_000)
    # Per request: $7.50 (hand-checked). 1000/day -> $7500/day.
    assert out["cost_per_request_api_usd"] == 7.5
    assert out["daily_total_usd"] == 7500.0
    assert out["monthly_total_usd"] == 225000.0
    assert out["annual_total_usd"] == 2737500.0
    assert "PROJECTED" in out["label"]
    local = {"name": "L", "model": "m", "location": "local", "price_in": 0.0, "price_out": 0.0}
    out_local = analytics.simulate_costs(local, 1000, 500, 300, hardware_cost_per_hour=0.50,
                                          hardware_hours_per_day=10)
    assert out_local["daily_api_usd"] == 0.0
    assert out_local["daily_hardware_usd"] == 5.0
    assert "hardware" in out_local["note"].lower()
