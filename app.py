#!/usr/bin/env python3
"""ModelWeighIn web app (Flask). Run: ./run.sh or python app.py

Local-first AI model benchmarking: practical business tasks, deterministic
scoring, local vs cloud, reliability scores, evidence-based routing.
Working name - see NAME-CHECK-2026-12-08.md.
"""

import os
import re

from flask import Flask, Response, jsonify, render_template, request

from modelweighin import analytics, config, db, demo, hardware, reports, runner, tasks_data


def _sim_param():
    raw = request.args.get("simulated")
    if raw is None:
        return None
    return raw == "1"


def create_app(db_path=None):
    if db_path:
        config.DB_PATH = db_path
    app = Flask(__name__)
    conn = db.connect()
    db.init_db(conn)
    tasks_data.seed_builtin(conn)
    app.config["CONN"] = conn

    def C():
        return app.config["CONN"]

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/api/bootstrap")
    def bootstrap():
        settings = config.load_settings()
        return jsonify({
            "providers": db.list_providers(C()),
            "tasks": db.list_tasks(C()),
            "categories": analytics.categories(C()),
            "suite_name": tasks_data.SUITE_NAME,
            "suite_version": tasks_data.SUITE_VERSION if hasattr(tasks_data, "SUITE_VERSION") else None,
            "settings": settings,
            "demo_run_id": demo.demo_run_exists(C()),
            "hardware": hardware.snapshot(),
            "run_active": runner.is_running(),
            "active_run_id": runner.current_run_id(),
        })

    # ---------- providers ----------
    @app.route("/api/providers", methods=["POST"])
    def save_provider():
        data = request.get_json(force=True)
        for field in ("name", "model"):
            if not data.get(field):
                return jsonify({"error": f"{field} is required"}), 400
        provider = {
            "name": data["name"], "kind": data.get("kind", "openai-compatible"),
            "base_url": data.get("base_url", ""), "model": data["model"],
            "location": data.get("location", "cloud"),
            "timeout_s": float(data.get("timeout_s", 60)),
            "price_in": float(data.get("price_in", 0)), "price_out": float(data.get("price_out", 0)),
            "api_key_env": data.get("api_key_env", ""),
        }
        key = data.get("api_key")
        if key:
            env_name = provider["api_key_env"] or (
                re.sub(r"[^A-Z0-9]+", "_", data["name"].upper()).strip("_") + "_API_KEY")
            config.save_api_key(env_name, key)
            provider["api_key_env"] = env_name
        pid = db.upsert_provider(C(), provider)
        saved = db.get_provider(C(), pid)
        return jsonify({"provider": saved, "api_key_stored": bool(key),
                        "note": "API key saved to the local gitignored secrets file; "
                                "it is never stored in the database or shown again."})

    @app.route("/api/providers/<int:pid>/key", methods=["POST"])
    def save_provider_key(pid):
        prov = db.get_provider(C(), pid)
        if not prov:
            return jsonify({"error": "provider not found"}), 404
        data = request.get_json(force=True)
        env_name = data.get("api_key_env") or prov.get("api_key_env") or (
            re.sub(r"[^A-Z0-9]+", "_", prov["name"].upper()).strip("_") + "_API_KEY")
        if not data.get("api_key"):
            return jsonify({"error": "api_key is required"}), 400
        config.save_api_key(env_name, data["api_key"])
        prov["api_key_env"] = env_name
        db.upsert_provider(C(), prov)
        return jsonify({"ok": True, "api_key_env": env_name})

    # ---------- tasks ----------
    @app.route("/api/tasks", methods=["POST"])
    def save_task():
        data = request.get_json(force=True)
        for field in ("name", "category", "prompt", "eval_type"):
            if not data.get(field):
                return jsonify({"error": f"{field} is required"}), 400
        data.setdefault("eval_config", {})
        data.setdefault("repeats", 1)
        data.setdefault("suite", "Custom")
        data["builtin"] = 0
        tid = db.upsert_task(C(), data)
        return jsonify({"task": db.get_task(C(), tid)})

    # ---------- runs ----------
    @app.route("/api/runs", methods=["POST"])
    def start():
        data = request.get_json(force=True)
        params = {"temperature": float(data.get("temperature", 0.0)),
                  "max_tokens": int(data.get("max_tokens", 512))}
        run_id, err = runner.start_run(
            C(), [int(x) for x in data.get("task_ids", [])],
            [int(x) for x in data.get("provider_ids", [])],
            params=params,
            spending_cap=(float(data["spending_cap"]) if data.get("spending_cap") is not None else None),
            judge_provider_id=data.get("judge_provider_id"))
        if err:
            return jsonify({"error": err}), 409
        return jsonify({"run_id": run_id})

    @app.route("/api/runs/cancel", methods=["POST"])
    def cancel():
        return jsonify({"cancelled": runner.cancel_current(), "active": runner.is_running()})

    @app.route("/api/runs")
    def runs():
        return jsonify({"runs": db.list_runs(C(), simulated=_sim_param(),
                                             status=request.args.get("status")),
                        "run_active": runner.is_running(), "active_run_id": runner.current_run_id()})

    @app.route("/api/runs/<int:run_id>")
    def run_detail(run_id):
        run = db.get_run(C(), run_id)
        if not run:
            return jsonify({"error": "run not found"}), 404
        return jsonify({"run": run, "results": db.run_results(C(), run_id)})

    # ---------- analytics ----------
    @app.route("/api/leaderboard")
    def leaderboard():
        return jsonify({"leaderboard": analytics.leaderboard(C(), simulated=_sim_param()),
                        "simulated": _sim_param()})

    @app.route("/api/category-scores")
    def category_scores():
        return jsonify({"categories": analytics.categories(C()),
                        "scores": analytics.category_scores(C(), simulated=_sim_param())})

    @app.route("/api/selector")
    def selector():
        category = request.args.get("category", "")
        priorities = {"quality": float(request.args.get("quality", 0.6)),
                      "cost": float(request.args.get("cost", 0.25)),
                      "speed": float(request.args.get("speed", 0.15))}
        return jsonify(analytics.smart_selector(C(), category, priorities, simulated=_sim_param()))

    @app.route("/api/router")
    def router_json():
        return jsonify(analytics.build_router(C(), simulated=_sim_param()))

    @app.route("/api/router.yaml")
    def router_yaml():
        text = analytics.router_yaml(analytics.build_router(C(), simulated=_sim_param()))
        return Response(text, mimetype="text/yaml",
                        headers={"Content-Disposition": "attachment; filename=modelweighin-routing.yaml"})

    @app.route("/api/simulator", methods=["POST"])
    def simulator():
        data = request.get_json(force=True)
        prov = db.get_provider(C(), int(data.get("provider_id", 0)))
        if not prov:
            return jsonify({"error": "provider not found"}), 404
        return jsonify(analytics.simulate_costs(
            prov, int(data.get("requests_per_day", 1000)),
            int(data.get("avg_prompt_tokens", 500)), int(data.get("avg_completion_tokens", 300)),
            hardware_cost_per_hour=(float(data["hardware_cost_per_hour"])
                                    if data.get("hardware_cost_per_hour") else None),
            hardware_hours_per_day=float(data.get("hardware_hours_per_day", 24))))

    @app.route("/api/hardware")
    def hw():
        return jsonify(hardware.snapshot())

    # ---------- demo ----------
    @app.route("/api/demo/load", methods=["POST"])
    def load_demo():
        run_id = demo.seed_demo(C())
        return jsonify({"demo_run_id": run_id,
                        "note": "SIMULATED demo data loaded. All demo figures are computed "
                                "from scripted responses and are labeled simulated everywhere."})

    # ---------- exports & reports ----------
    @app.route("/api/export/run/<int:run_id>.json")
    def export_json(run_id):
        payload = reports.run_export_json(C(), run_id)
        if payload is None:
            return jsonify({"error": "run not found"}), 404
        return jsonify(payload)

    @app.route("/api/export/run/<int:run_id>.csv")
    def export_csv(run_id):
        run = db.get_run(C(), run_id)
        if not run:
            return jsonify({"error": "run not found"}), 404
        text = reports.results_csv(db.run_results(C(), run_id))
        return Response(text, mimetype="text/csv",
                        headers={"Content-Disposition": f"attachment; filename=modelweighin-run-{run_id}.csv"})

    @app.route("/api/export/report/<int:run_id>.md")
    def export_report_md(run_id):
        text = reports.report_markdown(C(), run_id)
        if text is None:
            return jsonify({"error": "run not found"}), 404
        return Response(text, mimetype="text/markdown",
                        headers={"Content-Disposition": f"attachment; filename=modelweighin-report-{run_id}.md"})

    @app.route("/report/run/<int:run_id>")
    def report_page(run_id):
        page = reports.report_html(C(), run_id)
        if page is None:
            return "run not found", 404
        return Response(page, mimetype="text/html")

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("MODELWEIGHIN_PORT", "5003"))
    print(f"ModelWeighIn running at http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=False)
