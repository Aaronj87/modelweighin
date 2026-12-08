"""SQLite storage. Providers are stored WITHOUT API keys (only the name
of the environment variable that holds the key)."""

import json
import sqlite3
import threading
from datetime import datetime, timezone

from . import config

_lock = threading.Lock()


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(db_path=None):
    conn = sqlite3.connect(db_path or config.DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS providers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    kind TEXT NOT NULL DEFAULT 'openai-compatible',
    base_url TEXT NOT NULL DEFAULT '',
    model TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT 'cloud',
    timeout_s REAL NOT NULL DEFAULT 60,
    price_in REAL NOT NULL DEFAULT 0,
    price_out REAL NOT NULL DEFAULT 0,
    api_key_env TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    category TEXT NOT NULL,
    prompt TEXT NOT NULL,
    eval_type TEXT NOT NULL,
    eval_config TEXT NOT NULL DEFAULT '{}',
    repeats INTEGER NOT NULL DEFAULT 1,
    suite TEXT NOT NULL DEFAULT '',
    builtin INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    suite_name TEXT NOT NULL DEFAULT '',
    suite_version TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'running',
    simulated INTEGER NOT NULL DEFAULT 0,
    params TEXT NOT NULL DEFAULT '{}',
    spending_cap REAL NOT NULL DEFAULT 0,
    est_cost REAL NOT NULL DEFAULT 0,
    total_cost REAL NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    finished_at TEXT
);
CREATE TABLE IF NOT EXISTS results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id),
    task_id INTEGER NOT NULL REFERENCES tasks(id),
    provider_id INTEGER NOT NULL REFERENCES providers(id),
    repeat_idx INTEGER NOT NULL DEFAULT 0,
    response_text TEXT NOT NULL DEFAULT '',
    latency_ms REAL NOT NULL DEFAULT 0,
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    tokens_estimated INTEGER NOT NULL DEFAULT 0,
    cost REAL NOT NULL DEFAULT 0,
    score REAL,
    passed INTEGER,
    eval_detail TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'ok',
    error TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
"""


def init_db(conn):
    with _lock:
        conn.executescript(SCHEMA)
        conn.commit()


# ---------- providers ----------

def upsert_provider(conn, data):
    cols = ["name", "kind", "base_url", "model", "location", "timeout_s",
            "price_in", "price_out", "api_key_env"]
    values = [data.get(c, "" if c not in ("timeout_s", "price_in", "price_out") else 0) for c in cols]
    with _lock:
        cur = conn.execute(
            f"INSERT INTO providers ({','.join(cols)}, created_at) VALUES ({','.join('?' * len(cols))}, ?) "
            "ON CONFLICT(name) DO UPDATE SET " + ",".join(f"{c}=excluded.{c}" for c in cols[1:]),
            (*values, now_iso()))
        conn.commit()
        pid = cur.lastrowid
        if not pid:
            pid = conn.execute("SELECT id FROM providers WHERE name=?", (data["name"],)).fetchone()["id"]
    return pid


def list_providers(conn):
    return [dict(r) for r in conn.execute("SELECT * FROM providers ORDER BY name")]


def get_provider(conn, provider_id):
    row = conn.execute("SELECT * FROM providers WHERE id=?", (provider_id,)).fetchone()
    return dict(row) if row else None


# ---------- tasks ----------

def upsert_task(conn, data):
    with _lock:
        cur = conn.execute(
            "INSERT INTO tasks (name, category, prompt, eval_type, eval_config, repeats, suite, builtin, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(name) DO UPDATE SET category=excluded.category, "
            "prompt=excluded.prompt, eval_type=excluded.eval_type, eval_config=excluded.eval_config, "
            "repeats=excluded.repeats, suite=excluded.suite",
            (data["name"], data["category"], data["prompt"], data["eval_type"],
             json.dumps(data.get("eval_config", {})), int(data.get("repeats", 1)),
             data.get("suite", ""), int(data.get("builtin", 0)), now_iso()))
        conn.commit()
        tid = cur.lastrowid
        if not tid:
            tid = conn.execute("SELECT id FROM tasks WHERE name=?", (data["name"],)).fetchone()["id"]
    return tid


def list_tasks(conn, suite=None):
    if suite:
        rows = conn.execute("SELECT * FROM tasks WHERE suite=? ORDER BY category, name", (suite,))
    else:
        rows = conn.execute("SELECT * FROM tasks ORDER BY category, name")
    out = []
    for r in rows:
        d = dict(r)
        d["eval_config"] = json.loads(d["eval_config"] or "{}")
        out.append(d)
    return out


def get_task(conn, task_id):
    row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["eval_config"] = json.loads(d["eval_config"] or "{}")
    return d


# ---------- runs & results ----------

def create_run(conn, suite_name, suite_version, simulated, params, spending_cap, est_cost):
    with _lock:
        cur = conn.execute(
            "INSERT INTO runs (suite_name, suite_version, status, simulated, params, spending_cap, est_cost, created_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (suite_name, suite_version, "running", int(simulated), json.dumps(params),
             spending_cap, est_cost, now_iso()))
        conn.commit()
        return cur.lastrowid


def finish_run(conn, run_id, status, total_cost, notes=""):
    with _lock:
        conn.execute("UPDATE runs SET status=?, total_cost=?, notes=?, finished_at=? WHERE id=?",
                     (status, total_cost, notes, now_iso(), run_id))
        conn.commit()


def add_result(conn, data):
    with _lock:
        cur = conn.execute(
            "INSERT INTO results (run_id, task_id, provider_id, repeat_idx, response_text, latency_ms, "
            "prompt_tokens, completion_tokens, tokens_estimated, cost, score, passed, eval_detail, status, error, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (data["run_id"], data["task_id"], data["provider_id"], data.get("repeat_idx", 0),
             data.get("response_text", ""), data.get("latency_ms", 0), data.get("prompt_tokens", 0),
             data.get("completion_tokens", 0), int(data.get("tokens_estimated", 0)), data.get("cost", 0.0),
             data.get("score"), None if data.get("passed") is None else int(data["passed"]),
             json.dumps(data.get("eval_detail", {})), data.get("status", "ok"),
             data.get("error", ""), data.get("created_at", now_iso())))
        conn.commit()
        return cur.lastrowid


def list_runs(conn, simulated=None, status=None):
    sql = "SELECT * FROM runs WHERE 1=1"
    args = []
    if simulated is not None:
        sql += " AND simulated=?"
        args.append(int(simulated))
    if status:
        sql += " AND status=?"
        args.append(status)
    sql += " ORDER BY id DESC"
    out = []
    for r in conn.execute(sql, args):
        d = dict(r)
        d["params"] = json.loads(d["params"] or "{}")
        out.append(d)
    return out


def get_run(conn, run_id):
    row = conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["params"] = json.loads(d["params"] or "{}")
    return d


def run_results(conn, run_id):
    rows = conn.execute(
        "SELECT r.*, t.name AS task_name, t.category AS category, p.name AS provider_name, "
        "p.model AS provider_model, p.location AS provider_location "
        "FROM results r JOIN tasks t ON t.id=r.task_id JOIN providers p ON p.id=r.provider_id "
        "WHERE r.run_id=? ORDER BY t.category, t.name, p.name, r.repeat_idx", (run_id,))
    out = []
    for r in rows:
        d = dict(r)
        d["eval_detail"] = json.loads(d["eval_detail"] or "{}")
        out.append(d)
    return out


def all_results(conn, simulated=None):
    sql = ("SELECT r.*, t.name AS task_name, t.category AS category, t.eval_type AS eval_type, "
           "p.name AS provider_name, p.model AS provider_model, p.location AS provider_location "
           "FROM results r JOIN tasks t ON t.id=r.task_id JOIN providers p ON p.id=r.provider_id "
           "JOIN runs ru ON ru.id=r.run_id")
    args = []
    if simulated is not None:
        sql += " WHERE ru.simulated=?"
        args.append(int(simulated))
    sql += " ORDER BY r.id"
    out = []
    for r in conn.execute(sql, args):
        d = dict(r)
        d["eval_detail"] = json.loads(d["eval_detail"] or "{}")
        out.append(d)
    return out
