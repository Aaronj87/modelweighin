"""End-to-end runner tests against a local mock OpenAI-compatible server.
No real API, no real key, no network beyond 127.0.0.1."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from modelweighin import config, db, reports, runner


class MockHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        prompt = body.get("messages", [{}])[-1].get("content", "")
        if "SLOW" in prompt:
            time.sleep(5)
        if "READY" in prompt:
            text = "READY"
        elif "BADJSON" in prompt:
            text = '{"title": "x", "priority": "high"'
        else:
            text = "Mock response."
        payload = {"choices": [{"message": {"content": text}}],
                   "usage": {"prompt_tokens": 42, "completion_tokens": 7}}
        raw = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


@pytest.fixture(scope="module")
def mock_url():
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockHandler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    server.shutdown()


def _provider(conn, url, **over):
    data = {"name": "Mock", "kind": "openai-compatible", "base_url": url, "model": "mock-1",
            "location": "cloud", "timeout_s": 10, "price_in": 1.0, "price_out": 2.0,
            "api_key_env": ""}
    data.update(over)
    return db.upsert_provider(conn, data)


def _task(conn, name, prompt, eval_type, eval_config, repeats=1):
    return db.upsert_task(conn, {"name": name, "category": "Test", "prompt": prompt,
                                 "eval_type": eval_type, "eval_config": eval_config,
                                 "repeats": repeats, "suite": "Test", "builtin": 0})


def _run(conn, task_ids, provider_ids, cap=100.0, params=None):
    run_id = db.create_run(conn, "Test", "test", False, params or {"temperature": 0.0, "max_tokens": 64},
                           cap, 0.0)
    status = runner.execute_run(conn, run_id, task_ids, provider_ids,
                                params or {"temperature": 0.0, "max_tokens": 64},
                                cap, threading.Event())
    return run_id, status


def test_runner_success_scores_and_costs(conn, mock_url):
    pid = _provider(conn, mock_url)
    tid = _task(conn, "Ready check", "Say the word READY now.", "instruction",
                {"checks": [{"type": "equals", "value": "READY"}]})
    run_id, status = _run(conn, [tid], [pid])
    assert status == "completed"
    results = db.run_results(conn, run_id)
    assert len(results) == 1
    r = results[0]
    assert r["status"] == "ok" and r["passed"] == 1 and r["score"] == 1.0
    assert r["prompt_tokens"] == 42 and r["completion_tokens"] == 7
    # (42 * $1 + 7 * $2) / 1M = $0.000056
    assert abs(r["cost"] - 0.000056) < 1e-9


def test_runner_invalid_json_detected(conn, mock_url):
    pid = _provider(conn, mock_url)
    tid = _task(conn, "JSON check", "Reply BADJSON please", "json_schema",
                {"fields": {"priority": {"equals": "high"}}})
    run_id, status = _run(conn, [tid], [pid])
    r = db.run_results(conn, run_id)[0]
    assert status == "completed"
    assert r["score"] == 0.0 and r["passed"] == 0
    assert r["eval_detail"]["json_valid"] is False


def test_runner_timeout_recorded(conn, mock_url):
    pid = _provider(conn, mock_url, timeout_s=1)
    tid = _task(conn, "Slow check", "This is a SLOW prompt", "exact", {"expected": "x"})
    run_id, status = _run(conn, [tid], [pid])
    r = db.run_results(conn, run_id)[0]
    assert status == "completed"
    assert r["status"] == "timeout" and r["score"] is None


def test_spending_cap_refuses_before_any_request(conn, mock_url):
    pid = _provider(conn, mock_url, price_out=10000.0)
    tid = _task(conn, "Pricey", "Say READY", "exact", {"expected": "READY"})
    run_id, err = runner.start_run(conn, [tid], [pid],
                                    params={"temperature": 0.0, "max_tokens": 512},
                                    spending_cap=0.01)
    assert err is None
    run = db.get_run(conn, run_id)
    assert run["status"] == "refused"
    assert db.run_results(conn, run_id) == []


def test_spending_cap_stops_mid_run(conn, mock_url):
    # Usage is fixed by the mock (42 in / 7 out). price_out huge so the
    # first completed request blows a tiny cap.
    pid = _provider(conn, mock_url, price_in=0.0, price_out=1_000_000.0)
    t1 = _task(conn, "First", "Say READY", "exact", {"expected": "READY"})
    t2 = _task(conn, "Second", "Say READY again", "exact", {"expected": "READY"})
    run_id, status = _run(conn, [t1, t2], [pid], cap=1.0)
    assert status == "stopped_cap"
    assert len(db.run_results(conn, run_id)) == 1  # second task never ran


def test_cancellation(conn, mock_url):
    pid = _provider(conn, mock_url)
    tid = _task(conn, "Cancel check", "Say READY", "exact", {"expected": "READY"}, repeats=3)
    run_id = db.create_run(conn, "Test", "test", False, {}, 100.0, 0.0)
    event = threading.Event()
    event.set()
    status = runner.execute_run(conn, run_id, [tid], [pid],
                                {"temperature": 0.0, "max_tokens": 64}, 100.0, event)
    assert status == "cancelled"
    assert db.run_results(conn, run_id) == []


def test_api_key_never_persisted(conn, mock_url, tmp_path, monkeypatch):
    fake_key = "sk-FAKE-test-key-1234567890"
    secrets_path = tmp_path / "secrets.local.json"
    monkeypatch.setattr(config, "SECRETS_PATH", str(secrets_path))
    config.save_api_key("MOCK_PROVIDER_API_KEY", fake_key)
    assert config.get_api_key("MOCK_PROVIDER_API_KEY") == fake_key
    pid = _provider(conn, mock_url, api_key_env="MOCK_PROVIDER_API_KEY")
    tid = _task(conn, "Key check", "Say READY", "exact", {"expected": "READY"})
    run_id, status = _run(conn, [tid], [pid])
    assert status == "completed"
    db_bytes = open(conn.execute("PRAGMA database_list").fetchone()["file"], "rb").read()
    assert fake_key.encode() not in db_bytes
    export = reports.run_export_json(conn, run_id)
    assert fake_key not in json.dumps(export)
    assert fake_key not in reports.results_csv(db.run_results(conn, run_id))
    assert fake_key not in (reports.report_markdown(conn, run_id) or "")
