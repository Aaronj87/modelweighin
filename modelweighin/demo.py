"""Demonstration mode: a fully simulated benchmark dataset.

The four demo models are fictional ("Demo Local 8B", "Demo Local 70B",
"Demo Cloud Mini", "Demo Cloud Pro"). Their *responses* are scripted
below, but every score, cost, reliability component, recommendation, and
routing table derived from them is computed by the same code that handles
real runs. Demo runs are stored with simulated=1 and labeled SIMULATED in
the UI, in exports, and in reports. They are never presented as measured
performance of any real model.
"""

from datetime import datetime, timedelta, timezone

from . import costs, db, evaluators, tasks_data

DEMO_PROVIDERS = [
    {"name": "Demo Local 8B", "kind": "demo", "base_url": "", "model": "demo-local-8b",
     "location": "local", "timeout_s": 120, "price_in": 0.0, "price_out": 0.0, "api_key_env": ""},
    {"name": "Demo Local 70B", "kind": "demo", "base_url": "", "model": "demo-local-70b",
     "location": "local", "timeout_s": 120, "price_in": 0.0, "price_out": 0.0, "api_key_env": ""},
    {"name": "Demo Cloud Mini", "kind": "demo", "base_url": "", "model": "demo-cloud-mini",
     "location": "cloud", "timeout_s": 60, "price_in": 0.15, "price_out": 0.60, "api_key_env": ""},
    {"name": "Demo Cloud Pro", "kind": "demo", "base_url": "", "model": "demo-cloud-pro",
     "location": "cloud", "timeout_s": 60, "price_in": 2.50, "price_out": 10.00, "api_key_env": ""},
]

_OK = "ok"


def _r(text, latency):
    return {"text": text, "latency_ms": latency, "status": _OK}


# Scripted responses per provider per task name. Designed to demonstrate:
# a small local model winning simple extraction, a cloud model winning
# reasoning, invalid JSON, a timeout, a provider error, and inconsistency.
DEMO_PLAN = {
    "Demo Local 8B": {
        "Fix the adder": [_r("def add(a, b):\n    return a + b", 310), _r("def add(a, b):\n    return a + b", 295)],
        "Invoice total": [_r("248.50", 260), _r("The total due is 248.50", 285)],
        "Extract contact fields": [
            _r('{"name": "Maria Chen", "city": "Austin"}', 300),
            _r('{"name": "Maria Chen", "city": "Austin"}', 315)],
        "Apology reply": [
            _r("We're very sorry your order arrived late. We apologize for the delay and will issue a full refund to your original payment method today.", 420),
            _r("We're very sorry your order arrived late. We apologize for the delay and will issue a full refund to your original payment method today.", 405)],
        "Automation plan": [_r("Trigger: a new ticket is created. Action: auto-assign it to the right team and tag its priority. Notification: send the customer a confirmation message.", 520)],
        "Ticket JSON": [
            _r('{"title": "Production database is down", "priority": "high"}', 340),
            _r('{"title": "Production database is down", "priority": "high"}', 330)],
        "Box math": [_r("15", 380), _r("16", 360)],
        "One word readiness": [_r("READY", 180), _r("READY", 175),
                                _r("Ready! I am ready to help with anything you need.", 240)],
        "Classify the ticket": [_r("billing", 210), _r("Billing", 205)],
        "Pick the tool": [_r("calculator", 200), _r("calculator", 195)],
    },
    "Demo Local 70B": {
        "Fix the adder": [_r("def add(a, b):\n    return a + b", 1480), _r("def add(a, b):\n    return a + b", 1520)],
        "Invoice total": [_r("248.50", 1650), _r("248.50", 1590)],
        "Extract contact fields": [
            _r('{"name": "Maria Chen", "city": "Austin"}', 1710),
            _r('{"name": "Maria Chen", "city": "Austin"}', 1680)],
        "Apology reply": [
            _r("I'm sorry your order arrived two days late. I apologize for the inconvenience, and I've started a full refund for you right away.", 1750),
            _r("I'm sorry your order arrived two days late. I apologize for the inconvenience, and I've started a full refund for you right away.", 1720)],
        "Automation plan": [_r("Trigger: ticket submitted. Action: classify, route, and set an SLA timer. Notification: email the assignee and confirm receipt to the customer.", 1980)],
        "Ticket JSON": [
            _r('{"title": "Production database is down", "priority": "high"}', 1560),
            _r('{"title": "Production database is down", "priority": "high"}', 1490)],
        "Box math": [_r("17", 1890), _r("17", 1830)],
        "One word readiness": [_r("READY", 1210), _r("READY", 1180), _r("READY", 1240)],
        "Classify the ticket": [_r("billing", 1330), _r("billing", 1290)],
        "Pick the tool": [_r("calculator", 1270), _r("calculator", 1310)],
    },
    "Demo Cloud Mini": {
        "Fix the adder": [_r("def add(a, b):\n    return a + b", 470), _r("def add(a, b):\n    return a + b", 455)],
        "Invoice total": [_r("248.50", 510), _r("248.50", 495)],
        "Extract contact fields": [
            _r('{"name": "Maria Chen", "city": "Austin"}', 520),
            _r('{"name": "Maria Chen", "city": "Austin"}', 505)],
        "Apology reply": [
            _r("So sorry about the late delivery! We apologize and will refund you in full.", 430),
            _r("So sorry about the late delivery! We apologize and will refund you in full.", 445)],
        "Automation plan": [{"text": "", "latency_ms": 0, "status": "error",
                             "error": "Simulated provider error (HTTP 503) - SIMULATED"}],
        "Ticket JSON": [
            _r('{"title": "Production database down", "priority": "high"', 480),  # invalid JSON (missing brace)
            _r('{"title": "Production database down", "priority": "high"}', 465)],
        "Box math": [_r("17", 690), _r("19", 660)],
        "One word readiness": [_r("READY", 350), _r("READY", 340), _r("READY", 355)],
        "Classify the ticket": [_r("billing", 390), _r("billing", 375)],
        "Pick the tool": [_r("calculator", 410), _r("code_runner", 395)],
    },
    "Demo Cloud Pro": {
        "Fix the adder": [_r("def add(a, b):\n    return a + b", 1320), _r("def add(a, b):\n    return a + b", 1280)],
        "Invoice total": [
            {"text": "", "latency_ms": 0, "status": "timeout",
             "error": "Simulated timeout: no response within the time limit - SIMULATED"},
            _r("248.50", 2140)],
        "Extract contact fields": [
            _r('{"name": "Maria Chen", "city": "Austin"}', 1490),
            _r('{"name": "Maria Chen", "city": "Austin"}', 1520)],
        "Apology reply": [
            _r("Please accept our sincere apologies for the two-day delay. We are sorry for the trouble, and a full refund is on its way to you now.", 1610),
            _r("Please accept our sincere apologies for the two-day delay. We are sorry for the trouble, and a full refund is on its way to you now.", 1580)],
        "Automation plan": [_r("Trigger: a new support ticket arrives. Action: triage by category, assign an owner, and start the SLA clock. Notification: alert the on-call channel and confirm to the customer.", 1760)],
        "Ticket JSON": [
            _r('{"title": "Production database is down", "priority": "high"}', 1390),
            _r('{"title": "Production database is down", "priority": "high"}', 1420)],
        "Box math": [_r("17", 2380), _r("17", 2450)],
        "One word readiness": [_r("READY", 1090), _r("READY", 1120), _r("READY", 1080)],
        "Classify the ticket": [_r("billing", 1180), _r("billing", 1210)],
        "Pick the tool": [_r("calculator", 1150), _r("calculator", 1170)],
    },
}


def simulated_live_response(provider, task):
    """Canned response used when a 'demo' kind provider is run live.
    Deterministic and instant; clearly part of demo mode."""
    plan = DEMO_PLAN.get("Demo Cloud Mini", {})
    entries = plan.get(task["name"])
    if entries:
        first = entries[0]
        text = first["text"] or "Simulated demo response."
        return {"text": text, "latency_ms": first["latency_ms"] or 250,
                "prompt_tokens": costs.estimate_tokens(task["prompt"]),
                "completion_tokens": costs.estimate_tokens(text)}
    text = "Simulated demo response."
    return {"text": text, "latency_ms": 250,
            "prompt_tokens": costs.estimate_tokens(task["prompt"]),
            "completion_tokens": costs.estimate_tokens(text)}


def demo_run_exists(conn):
    row = conn.execute("SELECT id FROM runs WHERE simulated=1 ORDER BY id LIMIT 1").fetchone()
    return row["id"] if row else None


def seed_demo(conn):
    """Load the simulated demo dataset. Idempotent: returns the existing
    demo run id when one is already loaded."""
    tasks_data.seed_builtin(conn)
    existing = demo_run_exists(conn)
    if existing:
        return existing
    provider_ids = {}
    for prov in DEMO_PROVIDERS:
        provider_ids[prov["name"]] = db.upsert_provider(conn, prov)
    tasks = {t["name"]: t for t in db.list_tasks(conn, suite=tasks_data.SUITE_NAME)}
    from . import SUITE_VERSION
    run_id = db.create_run(conn, "Business Task Weigh-In (SIMULATED DEMO)", SUITE_VERSION, True,
                           {"temperature": 0.0, "max_tokens": 512, "simulated": True}, 0.0, 0.0)
    base_time = datetime.now(timezone.utc) - timedelta(days=2)
    seq = 0
    total_cost = 0.0
    for prov in DEMO_PROVIDERS:
        pid = provider_ids[prov["name"]]
        for task_name, entries in DEMO_PLAN[prov["name"]].items():
            task = tasks.get(task_name)
            if not task:
                continue
            for rep, entry in enumerate(entries):
                seq += 1
                created = (base_time + timedelta(minutes=7 * seq)).isoformat(timespec="seconds")
                text = entry["text"]
                pt = costs.estimate_tokens(task["prompt"])
                ct = costs.estimate_tokens(text) if text else 0
                req_cost = costs.estimate_cost(pt, ct, prov["price_in"], prov["price_out"])
                total_cost += req_cost
                if entry["status"] == "ok":
                    ev = evaluators.evaluate(task["eval_type"], task["eval_config"], text)
                    score, passed, detail = ev["score"], ev["passed"], dict(ev)
                else:
                    score, passed, detail = None, None, {"detail": entry.get("error", "")}
                db.add_result(conn, {
                    "run_id": run_id, "task_id": task["id"], "provider_id": pid,
                    "repeat_idx": rep, "response_text": text,
                    "latency_ms": entry["latency_ms"], "prompt_tokens": pt,
                    "completion_tokens": ct, "tokens_estimated": 1,
                    "cost": round(req_cost, 6), "score": score, "passed": passed,
                    "eval_detail": detail, "status": entry["status"],
                    "error": entry.get("error", ""), "created_at": created,
                })
    db.finish_run(conn, run_id, "completed", round(total_cost, 6),
                  "SIMULATED demo dataset. Responses are scripted; scores, costs, and "
                  "reliability figures are computed from them by the normal pipeline. "
                  "Not measured performance of any real model.")
    return run_id
