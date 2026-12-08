"""Exports and evaluation reports. Exports never contain API keys: the
database itself never stores them, and these serializers only read
database fields."""

import csv
import html
import io
import json

from . import analytics, db

RESULT_FIELDS = ["run_id", "provider_name", "provider_model", "provider_location",
                 "task_name", "category", "repeat_idx", "status", "score", "passed",
                 "latency_ms", "prompt_tokens", "completion_tokens", "tokens_estimated",
                 "cost", "error", "created_at"]


def results_csv(results):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=RESULT_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for r in results:
        writer.writerow(r)
    return buf.getvalue()


def run_export_json(conn, run_id):
    run = db.get_run(conn, run_id)
    if not run:
        return None
    results = db.run_results(conn, run_id)
    return {"run": run, "simulated": bool(run["simulated"]),
            "warning": "SIMULATED DATA - not measured model performance." if run["simulated"] else None,
            "results": results}


def report_markdown(conn, run_id):
    run = db.get_run(conn, run_id)
    if not run:
        return None
    results = db.run_results(conn, run_id)
    sim = bool(run["simulated"])
    lines = [f"# ModelWeighIn evaluation report - run #{run_id}", ""]
    if sim:
        lines += ["> **SIMULATED DATA.** This run uses the built-in demo dataset with fictional "
                  "models. Figures are computed from scripted responses and are NOT measured "
                  "performance of any real model.", ""]
    lines += [
        f"- Suite: {run['suite_name']} (version {run['suite_version']})",
        f"- Status: {run['status']}",
        f"- Started: {run['created_at']}",
        f"- Parameters: {json.dumps(run['params'])}",
        f"- Total estimated cost: ${run['total_cost']:.4f}",
        "",
        "## Methodology",
        "",
        "Each task was sent identically to every selected model. Responses were scored by "
        "deterministic evaluators (exact / contains / numeric tolerance / JSON schema / "
        "instruction checks). Costs are estimates from each provider's configured price per "
        "1M tokens, never reconciled against an invoice. See METHODOLOGY.md for the "
        "Reliability Score formula.",
        "",
        "## Per-model summary",
        "",
        "| Model | Location | Attempts | Avg score | Pass rate | Avg latency (ms) | Total cost ($) | Reliability |",
        "|---|---|---|---|---|---|---|---|",
    ]
    by_provider = {}
    for r in results:
        by_provider.setdefault(r["provider_id"], []).append(r)
    providers = {p["id"]: p for p in db.list_providers(conn)}
    for pid, rows in by_provider.items():
        joined = []
        for r in rows:
            d = dict(r)
            task = db.get_task(conn, r["task_id"])
            d["eval_type"] = task["eval_type"] if task else ""
            joined.append(d)
        stats = analytics.provider_stats(joined)
        prov = providers.get(pid, {})
        rel = stats["reliability"]["score"]
        lines.append(
            f"| {prov.get('name', pid)} ({prov.get('model', '')}) | {prov.get('location', '')} | "
            f"{stats['attempts']} | {stats['avg_score']} | {stats['pass_rate']} | "
            f"{stats['avg_latency_ms']} | {stats['total_cost']:.6f} | "
            f"{rel if rel is not None else 'n/a'} |")
    lines += ["", "## Reliability components", ""]
    for pid, rows in by_provider.items():
        joined = []
        for r in rows:
            d = dict(r)
            task = db.get_task(conn, r["task_id"])
            d["eval_type"] = task["eval_type"] if task else ""
            joined.append(d)
        rel = analytics.reliability_score(joined)
        prov = providers.get(pid, {})
        lines.append(f"- **{prov.get('name', pid)}**: score {rel['score']}, components "
                     f"{json.dumps(rel['components'])}, weights {json.dumps(rel['weights_used'])}")
    lines += ["", "## Recommendations (evidence-based)", ""]
    router = analytics.build_router(conn, simulated=True if sim else None)
    if router["routes"]:
        for cat, route in router["routes"].items():
            ev = route["evidence"]
            lines.append(f"- {cat}: **{route['provider']}** ({route['model']}) - avg score "
                         f"{ev['avg_score']}, avg cost ${ev['avg_cost_per_request']:.6f}, "
                         f"{ev['samples']} samples.")
    else:
        lines.append("- No measured data available yet.")
    lines.append("")
    return "\n".join(lines)


def report_html(conn, run_id):
    md = report_markdown(conn, run_id)
    if md is None:
        return None
    run = db.get_run(conn, run_id)
    body_rows = []
    for line in md.splitlines():
        if line.startswith("# "):
            body_rows.append(f"<h1>{html.escape(line[2:])}</h1>")
        elif line.startswith("## "):
            body_rows.append(f"<h2>{html.escape(line[3:])}</h2>")
        elif line.startswith("> "):
            body_rows.append(f"<p class='warn'>{html.escape(line[2:])}</p>")
        elif line.startswith("- "):
            body_rows.append(f"<p>{html.escape(line[2:])}</p>")
        elif line.startswith("|") or line.startswith("---"):
            body_rows.append(f"<pre>{html.escape(line)}</pre>")
        elif line.strip():
            body_rows.append(f"<p>{html.escape(line)}</p>")
    sim_class = "sim" if run["simulated"] else ""
    return ("<!doctype html><html><head><meta charset='utf-8'>"
            f"<title>ModelWeighIn report - run #{run_id}</title>"
            "<style>body{font-family:system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem}"
            ".warn{background:#fff3cd;border:1px solid #e0a800;padding:.6rem;border-radius:6px}"
            "@media print{body{margin:0}}</style></head>"
            f"<body class='{sim_class}'>" + "\n".join(body_rows) + "</body></html>")
