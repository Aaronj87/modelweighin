import pytest

from modelweighin import analytics, db, demo


def test_demo_loads_and_is_labeled(conn):
    run_id = demo.seed_demo(conn)
    run = db.get_run(conn, run_id)
    assert run["simulated"] == 1
    assert run["status"] == "completed"
    assert "SIMULATED" in run["notes"]
    # Idempotent: loading again returns the same run.
    assert demo.seed_demo(conn) == run_id


def test_demo_showcase_outcomes(conn):
    run_id = demo.seed_demo(conn)
    results = db.run_results(conn, run_id)
    by = {}
    for r in results:
        by.setdefault((r["provider_name"], r["task_name"]), []).append(r)
    # Small local model: perfect, fast extraction.
    extraction = by[("Demo Local 8B", "Extract contact fields")]
    assert all(r["passed"] == 1 for r in extraction)
    assert max(r["latency_ms"] for r in extraction) < 400
    # Cloud pro wins the math task; small local model fails it.
    assert all(r["passed"] == 1 for r in by[("Demo Cloud Pro", "Box math")])
    assert all(r["passed"] == 0 for r in by[("Demo Local 8B", "Box math")])
    # Invalid JSON from Demo Cloud Mini is detected as invalid.
    ticket = by[("Demo Cloud Mini", "Ticket JSON")]
    assert any(r["eval_detail"]["json_valid"] is False for r in ticket)
    # A timeout and an error exist and are recorded as such.
    invoice = by[("Demo Cloud Pro", "Invoice total")]
    assert any(r["status"] == "timeout" for r in invoice)
    plan = by[("Demo Cloud Mini", "Automation plan")]
    assert plan[0]["status"] == "error"
    # Repeated-run inconsistency: Local 8B does not always say exactly READY.
    ready = by[("Demo Local 8B", "One word readiness")]
    assert len(ready) == 3 and any(r["passed"] == 0 for r in ready)
    # Leaderboard over demo data lists all four demo models.
    board = analytics.leaderboard(conn, simulated=True)
    assert {b["provider_name"] for b in board} == {
        "Demo Local 8B", "Demo Local 70B", "Demo Cloud Mini", "Demo Cloud Pro"}
    assert all(b["reliability"]["score"] is not None for b in board)


@pytest.fixture()
def client(tmp_path):
    import app as app_module
    flask_app = app_module.create_app(str(tmp_path / "web.db"))
    flask_app.config["TESTING"] = True
    return flask_app.test_client()


def test_app_smoke_and_demo_pages(client):
    home = client.get("/")
    assert home.status_code == 200
    assert b"ModelWeighIn" in home.data
    boot = client.get("/api/bootstrap")
    assert boot.status_code == 200
    loaded = client.post("/api/demo/load")
    assert loaded.status_code == 200
    run_id = loaded.get_json()["demo_run_id"]
    board = client.get("/api/leaderboard?simulated=1")
    assert board.status_code == 200
    names = {b["provider_name"] for b in board.get_json()["leaderboard"]}
    assert "Demo Local 8B" in names
    report = client.get(f"/report/run/{run_id}")
    assert report.status_code == 200
    assert b"SIMULATED" in report.data
    export = client.get(f"/api/export/run/{run_id}.json")
    assert export.status_code == 200
    assert export.get_json()["simulated"] is True
    hw = client.get("/api/hardware")
    assert hw.status_code == 200
    assert "cpu_count" in hw.get_json()
