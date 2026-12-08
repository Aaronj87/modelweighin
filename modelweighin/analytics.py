"""Aggregates, Reliability Score, Smart Model Selector, Model Router,
and the AI Cost Simulator.

Everything here is computed from results actually stored in the local
database (real runs the user executed, or the clearly labeled simulated
demo dataset). Nothing is invented: when there is no data, functions say
so instead of returning a recommendation.
"""

import re
from collections import defaultdict

from . import config


def _norm_response(text):
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def reliability_components(results):
    """Compute Reliability Score components for one provider's results.

    results: list of result dicts (with eval_type and eval_detail joined).
    Returns (components_dict, weights_used). Components with no data are
    omitted; the caller renormalizes weights over what exists.
    """
    if not results:
        return {}, {}
    ok = [r for r in results if r["status"] == "ok"]
    errors = [r for r in results if r["status"] == "error"]
    timeouts = [r for r in results if r["status"] == "timeout"]
    total = len(results)
    comps = {}
    if ok:
        scored = [r for r in ok if r.get("score") is not None]
        if scored:
            comps["correctness"] = sum(r["score"] for r in scored) / len(scored)
    instr = [r for r in ok if r.get("eval_type") == "instruction"]
    if instr:
        comps["instruction_following"] = sum(1 for r in instr if r.get("passed")) / len(instr)
    jsonr = [r for r in ok if r.get("eval_type") == "json_schema"]
    if jsonr:
        valid = sum(1 for r in jsonr if (r.get("eval_detail") or {}).get("json_valid"))
        comps["json_validity"] = valid / len(jsonr)
    comps["no_errors"] = 1.0 - (len(errors) / total)
    comps["no_timeouts"] = 1.0 - (len(timeouts) / total)
    # Consistency: per task, fraction of repeats equal to the modal response.
    groups = defaultdict(list)
    for r in ok:
        groups[r["task_id"]].append(_norm_response(r["response_text"]))
    multi = [v for v in groups.values() if len(v) >= 2]
    if multi:
        vals = []
        for responses in multi:
            counts = defaultdict(int)
            for resp in responses:
                counts[resp] += 1
            vals.append(max(counts.values()) / len(responses))
        comps["consistency"] = sum(vals) / len(vals)
    weights = config.load_settings()["reliability_weights"]
    return comps, weights


def reliability_score(results):
    """0-100 score plus the component breakdown. See METHODOLOGY.md."""
    comps, weights = reliability_components(results)
    if not comps:
        return {"score": None, "components": {}, "weights_used": {}}
    used = {k: weights.get(k, 0.0) for k in comps}
    total_w = sum(used.values()) or 1.0
    score = sum(comps[k] * used[k] for k in comps) / total_w
    return {"score": round(score * 100, 1),
            "components": {k: round(v, 4) for k, v in comps.items()},
            "weights_used": {k: round(v / total_w, 4) for k, v in used.items()}}


def provider_stats(results):
    """Aggregate stats for one provider from its result rows."""
    if not results:
        return None
    ok = [r for r in results if r["status"] == "ok"]
    scored = [r for r in ok if r.get("score") is not None]
    rel = reliability_score(results)
    return {
        "attempts": len(results),
        "completed": len(ok),
        "errors": sum(1 for r in results if r["status"] == "error"),
        "timeouts": sum(1 for r in results if r["status"] == "timeout"),
        "avg_score": round(sum(r["score"] for r in scored) / len(scored), 4) if scored else None,
        "pass_rate": round(sum(1 for r in scored if r.get("passed")) / len(scored), 4) if scored else None,
        "avg_latency_ms": round(sum(r["latency_ms"] for r in results) / len(results), 1),
        "total_cost": round(sum(r["cost"] for r in results), 6),
        "avg_cost": round(sum(r["cost"] for r in results) / len(results), 6),
        "total_tokens": sum(r["prompt_tokens"] + r["completion_tokens"] for r in results),
        "reliability": rel,
    }


def leaderboard(conn, simulated=None):
    """Per-provider aggregates across stored results."""
    from . import db
    results = db.all_results(conn, simulated=simulated)
    by_provider = {}
    for r in results:
        entry = by_provider.setdefault(r["provider_id"], {
            "provider_id": r["provider_id"], "provider_name": r["provider_name"],
            "model": r["provider_model"], "location": r["provider_location"], "results": []})
        entry["results"].append(r)
    board = []
    for entry in by_provider.values():
        stats = provider_stats(entry.pop("results"))
        entry.update(stats or {})
        board.append(entry)
    board.sort(key=lambda e: (e.get("avg_score") is not None, e.get("avg_score") or 0), reverse=True)
    return board


def category_scores(conn, simulated=None):
    """{provider_name: {category: avg_score}} for radar charts."""
    from . import db
    results = db.all_results(conn, simulated=simulated)
    acc = defaultdict(lambda: defaultdict(list))
    for r in results:
        if r["status"] == "ok" and r.get("score") is not None:
            acc[r["provider_name"]][r["category"]].append(r["score"])
    return {p: {c: round(sum(v) / len(v), 4) for c, v in cats.items()} for p, cats in acc.items()}


def categories(conn):
    from . import db
    return sorted({t["category"] for t in db.list_tasks(conn)})


def _category_provider_stats(conn, category, simulated=None):
    from . import db
    results = [r for r in db.all_results(conn, simulated=simulated) if r["category"] == category]
    by_provider = {}
    for r in results:
        by_provider.setdefault(r["provider_id"], {
            "provider_id": r["provider_id"], "provider_name": r["provider_name"],
            "model": r["provider_model"], "location": r["provider_location"], "results": []})
        by_provider[r["provider_id"]]["results"].append(r)
    stats = []
    for entry in by_provider.values():
        rows = entry.pop("results")
        ok = [r for r in rows if r["status"] == "ok" and r.get("score") is not None]
        if not ok:
            continue
        entry.update({
            "samples": len(rows),
            "avg_score": round(sum(r["score"] for r in ok) / len(ok), 4),
            "pass_rate": round(sum(1 for r in ok if r.get("passed")) / len(ok), 4),
            "avg_cost": round(sum(r["cost"] for r in rows) / len(rows), 6),
            "avg_latency_ms": round(sum(r["latency_ms"] for r in rows) / len(rows), 1),
        })
        stats.append(entry)
    return stats


def smart_selector(conn, category, priorities=None, simulated=None):
    """Recommend a model for a category from measured results only.

    priorities: {"quality": w, "cost": w, "speed": w} (any scale; normalized
    here). Returns {"recommendation": {...}|None, "evidence": [...], ...}.
    """
    priorities = priorities or {"quality": 0.6, "cost": 0.25, "speed": 0.15}
    stats = _category_provider_stats(conn, category, simulated=simulated)
    if not stats:
        return {"recommendation": None, "evidence": [],
                "reason": f"No measured results for category '{category}' yet. "
                          "Run the benchmark suite (or load the demo data) first."}
    total_w = sum(max(0.0, float(priorities.get(k, 0))) for k in ("quality", "cost", "speed")) or 1.0
    wq = float(priorities.get("quality", 0)) / total_w
    wc = float(priorities.get("cost", 0)) / total_w
    ws = float(priorities.get("speed", 0)) / total_w
    max_cost = max(s["avg_cost"] for s in stats) or 1e-9
    max_lat = max(s["avg_latency_ms"] for s in stats) or 1e-9
    for s in stats:
        cost_score = 1.0 - (s["avg_cost"] / max_cost if max_cost else 0.0)
        speed_score = 1.0 - (s["avg_latency_ms"] / max_lat if max_lat else 0.0)
        s["combined"] = round(wq * s["avg_score"] + wc * cost_score + ws * speed_score, 4)
    stats.sort(key=lambda s: s["combined"], reverse=True)
    best = stats[0]
    return {
        "recommendation": {
            "provider_id": best["provider_id"], "provider_name": best["provider_name"],
            "model": best["model"], "location": best["location"],
            "combined_score": best["combined"],
            "why": (f"Best weighted fit for '{category}' under priorities "
                    f"quality={wq:.2f}, cost={wc:.2f}, speed={ws:.2f}: measured avg score "
                    f"{best['avg_score']}, avg cost ${best['avg_cost']:.6f}/request, "
                    f"avg latency {best['avg_latency_ms']:.0f} ms over {best['samples']} samples."),
        },
        "evidence": stats,
        "reason": "",
    }


def build_router(conn, simulated=None):
    """Category -> best measured model, with evidence. Exportable."""
    from datetime import datetime, timezone
    routes = {}
    for cat in categories(conn):
        stats = _category_provider_stats(conn, cat, simulated=simulated)
        if not stats:
            continue
        stats.sort(key=lambda s: (s["avg_score"], -s["avg_cost"]), reverse=True)
        best = stats[0]
        routes[cat] = {
            "provider": best["provider_name"], "model": best["model"],
            "location": best["location"],
            "evidence": {"avg_score": best["avg_score"], "pass_rate": best["pass_rate"],
                         "avg_cost_per_request": best["avg_cost"],
                         "avg_latency_ms": best["avg_latency_ms"], "samples": best["samples"]},
        }
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "Measured benchmark results stored in this ModelWeighIn database"
                  + (" (SIMULATED demo data)" if simulated else ""),
        "simulated": bool(simulated),
        "method": "Per category, the provider with the highest mean evaluator score wins; ties break to lower average cost.",
        "routes": routes,
    }


def router_yaml(router):
    """Minimal YAML rendering of the routing table (no external deps)."""
    lines = ["# ModelWeighIn routing configuration",
             f"# Generated: {router['generated_at']}",
             f"# Source: {router['source']}",
             f"# Method: {router['method']}",
             "routes:"]
    for cat, route in router["routes"].items():
        ev = route["evidence"]
        lines.append(f"  {json_escape_key(cat)}:")
        lines.append(f"    provider: {route['provider']}")
        lines.append(f"    model: {route['model']}")
        lines.append(f"    location: {route['location']}")
        lines.append(f"    evidence:")
        lines.append(f"      avg_score: {ev['avg_score']}")
        lines.append(f"      pass_rate: {ev['pass_rate']}")
        lines.append(f"      avg_cost_per_request: {ev['avg_cost_per_request']}")
        lines.append(f"      avg_latency_ms: {ev['avg_latency_ms']}")
        lines.append(f"      samples: {ev['samples']}")
    return "\n".join(lines) + "\n"


def json_escape_key(text):
    return '"' + text.replace('"', '\\"') + '"' if any(c in text for c in ':#') else text


def simulate_costs(provider, requests_per_day, avg_prompt_tokens, avg_completion_tokens,
                   hardware_cost_per_hour=None, hardware_hours_per_day=24.0):
    """PROJECTED costs. API cost from the pricing table; local models show
    $0 API cost plus an optional user-supplied hardware cost."""
    from .costs import estimate_cost
    per_request_api = estimate_cost(avg_prompt_tokens, avg_completion_tokens,
                                    provider.get("price_in", 0), provider.get("price_out", 0))
    daily_api = per_request_api * requests_per_day
    daily_hw = 0.0
    if hardware_cost_per_hour:
        daily_hw = float(hardware_cost_per_hour) * float(hardware_hours_per_day)
    daily = daily_api + daily_hw
    return {
        "label": "PROJECTED (estimate from pricing table, not measured)",
        "provider": provider.get("name"), "model": provider.get("model"),
        "location": provider.get("location"),
        "requests_per_day": requests_per_day,
        "avg_prompt_tokens": avg_prompt_tokens,
        "avg_completion_tokens": avg_completion_tokens,
        "cost_per_request_api_usd": round(per_request_api, 6),
        "daily_api_usd": round(daily_api, 4),
        "daily_hardware_usd": round(daily_hw, 4),
        "daily_total_usd": round(daily, 4),
        "monthly_total_usd": round(daily * 30, 2),
        "annual_total_usd": round(daily * 365, 2),
        "note": ("Local model: API cost is $0. Hardware/electricity are excluded unless "
                 "a hardware cost per hour was entered."
                 if provider.get("location") == "local" else
                 "Cloud model: hardware cost does not apply."),
    }
