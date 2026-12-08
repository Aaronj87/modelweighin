"""Benchmark runner.

Runs selected tasks against selected providers sequentially (concurrency
limit = 1 by design, to keep local hardware and API spend predictable),
with:
  - an up-front estimated spending cap check (the run is refused before
    any request is made if the estimate exceeds the cap),
  - a live cap check (the run stops if actual spend exceeds the cap),
  - cooperative cancellation between requests,
  - full config recording (model id, params, suite version, timestamp)
    on every run for reproducibility.

API keys are resolved at call time from the environment / local secrets
file and are never written to the database, logs, or results.
"""

import threading

from . import config, costs, db, evaluators, providers as provider_client

_state_lock = threading.Lock()
_active = {"run_id": None, "cancel": None, "thread": None}


def is_running():
    with _state_lock:
        thread = _active.get("thread")
        return bool(thread and thread.is_alive())


def current_run_id():
    with _state_lock:
        return _active.get("run_id")


def cancel_current():
    with _state_lock:
        event = _active.get("cancel")
        if event is not None:
            event.set()
            return True
    return False


def estimate_run_cost(conn, task_ids, provider_ids, params):
    """Worst-case estimate: prompt tokens estimated from prompt text,
    completion tokens = max_tokens, priced per provider."""
    total = 0.0
    for pid in provider_ids:
        prov = db.get_provider(conn, pid)
        if not prov:
            continue
        for tid in task_ids:
            task = db.get_task(conn, tid)
            if not task:
                continue
            pt = costs.estimate_tokens(task["prompt"])
            total += costs.estimate_cost(pt, params.get("max_tokens", 512),
                                         prov["price_in"], prov["price_out"]) * int(task["repeats"])
    return round(total, 6)


def _judge_score(conn, judge_provider_id, task, response):
    """Optional AI judge. Returns an eval dict labeled as AI-judged, or a
    'not configured' result. Never used for demo data or in tests."""
    if not judge_provider_id:
        return {"score": None, "passed": None,
                "detail": "AI judge not configured; this task was not scored. "
                          "Deterministic evaluators are recommended.",
                "json_valid": None, "judge": "none"}
    judge = db.get_provider(conn, judge_provider_id)
    if not judge or judge["kind"] == "demo":
        return {"score": None, "passed": None, "detail": "AI judge provider invalid.",
                "json_valid": None, "judge": "none"}
    prompt = ("Score the following response to the task on a 0 to 1 scale for correctness and "
              "instruction compliance. Reply with only JSON: {\"score\": <number>, \"reason\": \"<short>\"}.\n\n"
              f"TASK:\n{task['prompt']}\n\nRESPONSE:\n{response}")
    try:
        out = provider_client.chat_completion(
            judge, prompt, {"temperature": 0.0, "max_tokens": 200},
            api_key=config.get_api_key(judge.get("api_key_env")))
        parsed, valid = evaluators._extract_json(out["text"])
        if valid and isinstance(parsed, dict) and "score" in parsed:
            score = max(0.0, min(1.0, float(parsed["score"])))
            return {"score": score, "passed": score >= 0.7,
                    "detail": f"AI-judged by {judge['name']}: {parsed.get('reason', '')} "
                              "(AI judge scores are subjective; treat as advisory.)",
                    "json_valid": None, "judge": "ai"}
    except Exception as exc:  # judge failure must not crash the run
        return {"score": None, "passed": None, "detail": f"AI judge call failed: {exc}",
                "json_valid": None, "judge": "ai"}
    return {"score": None, "passed": None, "detail": "AI judge returned an unparsable score.",
            "json_valid": None, "judge": "ai"}


def _call_provider(conn, provider, task, params):
    """Returns (status, text, latency_ms, prompt_tokens, completion_tokens,
    tokens_estimated, error)."""
    if provider["kind"] == "demo":
        from . import demo
        sim = demo.simulated_live_response(provider, task)
        return ("ok", sim["text"], sim["latency_ms"], sim["prompt_tokens"],
                sim["completion_tokens"], 0, "")
    try:
        out = provider_client.chat_completion(
            provider, task["prompt"], params,
            api_key=config.get_api_key(provider.get("api_key_env")))
    except provider_client.ProviderTimeout as exc:
        return ("timeout", "", 0, 0, 0, 0, str(exc))
    except provider_client.ProviderError as exc:
        return ("error", "", 0, 0, 0, 0, str(exc))
    pt, ct, estimated = out["prompt_tokens"], out["completion_tokens"], 0
    if not out["usage_reported"]:
        pt = costs.estimate_tokens(task["prompt"])
        ct = costs.estimate_tokens(out["text"])
        estimated = 1
    return ("ok", out["text"], out["latency_ms"], pt, ct, estimated, "")


def execute_run(conn, run_id, task_ids, provider_ids, params, spending_cap, cancel_event,
                judge_provider_id=None):
    """Execute a run synchronously. Used by the background thread and by
    tests. Returns the final run status."""
    total_cost = 0.0
    status = "completed"
    notes = ""
    cancelled = False
    for pid in provider_ids:
        if cancelled:
            break
        provider = db.get_provider(conn, pid)
        if not provider:
            continue
        for tid in task_ids:
            if cancelled:
                break
            task = db.get_task(conn, tid)
            if not task:
                continue
            for rep in range(int(task["repeats"])):
                if cancel_event is not None and cancel_event.is_set():
                    status, cancelled = "cancelled", True
                    notes = "Cancelled by user."
                    break
                st, text, latency, pt, ct, tok_est, err = _call_provider(conn, provider, task, params)
                req_cost = costs.estimate_cost(pt, ct, provider["price_in"], provider["price_out"])
                total_cost += req_cost
                if st == "ok":
                    if task["eval_type"] == "ai_judge":
                        ev = _judge_score(conn, judge_provider_id, task, text)
                    else:
                        ev = evaluators.evaluate(task["eval_type"], task["eval_config"], text)
                    score, passed = ev["score"], ev["passed"]
                    detail = dict(ev)
                else:
                    score, passed, detail = None, None, {"detail": err}
                db.add_result(conn, {
                    "run_id": run_id, "task_id": tid, "provider_id": pid, "repeat_idx": rep,
                    "response_text": text, "latency_ms": latency, "prompt_tokens": pt,
                    "completion_tokens": ct, "tokens_estimated": tok_est, "cost": round(req_cost, 6),
                    "score": score, "passed": passed, "eval_detail": detail,
                    "status": st, "error": err,
                })
                if spending_cap and total_cost > spending_cap:
                    status = "stopped_cap"
                    notes = (f"Stopped: actual estimated spend ${total_cost:.4f} exceeded "
                             f"the cap of ${spending_cap:.4f}.")
                    cancelled = True
                    break
    db.finish_run(conn, run_id, status, round(total_cost, 6), notes)
    return status


def start_run(conn, task_ids, provider_ids, params=None, spending_cap=None, judge_provider_id=None):
    """Validate, create the run row, and execute in a background thread.

    Returns (run_id, error). If the up-front estimate exceeds the cap the
    run is created with status 'refused' and no request is made.
    """
    settings = config.load_settings()
    params = params or {}
    params.setdefault("temperature", settings["default_temperature"])
    params.setdefault("max_tokens", settings["default_max_tokens"])
    if spending_cap is None:
        spending_cap = settings["default_spending_cap_usd"]
    if is_running():
        return None, "A benchmark run is already in progress."
    if not task_ids or not provider_ids:
        return None, "Select at least one task and one provider."
    from . import SUITE_VERSION
    est = estimate_run_cost(conn, task_ids, provider_ids, params)
    run_id = db.create_run(conn, "Custom run", SUITE_VERSION, False, params, spending_cap, est)
    if spending_cap and est > spending_cap:
        db.finish_run(conn, run_id, "refused", 0.0,
                      f"Refused before starting: estimated cost ${est:.4f} exceeds the "
                      f"spending cap of ${spending_cap:.4f}. No requests were made.")
        return run_id, None
    cancel_event = threading.Event()

    def _work():
        own_conn = db.connect()
        try:
            execute_run(own_conn, run_id, task_ids, provider_ids, params,
                        spending_cap, cancel_event, judge_provider_id)
        finally:
            own_conn.close()

    thread = threading.Thread(target=_work, daemon=True)
    with _state_lock:
        _active.update({"run_id": run_id, "cancel": cancel_event, "thread": thread})
    thread.start()
    return run_id, None
