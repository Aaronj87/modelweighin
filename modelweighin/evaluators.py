"""Deterministic evaluators.

Every evaluator takes (eval_config, response_text) and returns a dict:
  {"score": float 0..1, "passed": bool, "detail": str, "json_valid": bool|None}

No evaluator calls a network or an LLM. The optional AI judge lives in the
runner, is only used when a judge provider is explicitly configured, and
its scores are always labeled as AI-judged.
"""

import json
import re


def _norm(text, case_sensitive=False):
    text = (text or "").strip()
    text = re.sub(r"\s+", " ", text)
    return text if case_sensitive else text.lower()


def eval_exact(config, response):
    expected = config.get("expected", "")
    case_sensitive = bool(config.get("case_sensitive", False))
    got = _norm(response, case_sensitive)
    want = _norm(expected, case_sensitive)
    ok = got == want
    return {"score": 1.0 if ok else 0.0, "passed": ok,
            "detail": "exact match" if ok else f"expected {expected!r}, got {response.strip()[:80]!r}",
            "json_valid": None}


def eval_contains(config, response):
    required = config.get("required", [])
    forbidden = config.get("forbidden", [])
    hay = (response or "").lower()
    found = [r for r in required if r.lower() in hay]
    bad = [f for f in forbidden if f.lower() in hay]
    score = (len(found) / len(required)) if required else 1.0
    if bad:
        score = 0.0
    passed = len(found) == len(required) and not bad
    detail = f"found {len(found)}/{len(required)} required"
    if bad:
        detail += f"; forbidden present: {bad}"
    return {"score": round(score, 4), "passed": passed, "detail": detail, "json_valid": None}


_NUMBER_RE = re.compile(r"-?\$?\d[\d,]*\.?\d*")


def eval_numeric(config, response):
    expected = float(config.get("expected"))
    tol = float(config.get("tolerance", 0.0))
    matches = _NUMBER_RE.findall(response or "")
    if not matches:
        return {"score": 0.0, "passed": False, "detail": "no number found in response", "json_valid": None}
    # Prefer the last number in the response (models often show work first).
    raw = matches[-1].replace("$", "").replace(",", "")
    try:
        got = float(raw)
    except ValueError:
        return {"score": 0.0, "passed": False, "detail": f"unparsable number {raw!r}", "json_valid": None}
    ok = abs(got - expected) <= tol
    return {"score": 1.0 if ok else 0.0, "passed": ok,
            "detail": f"expected {expected} +/- {tol}, got {got}", "json_valid": None}


def _extract_json(text):
    """Parse JSON from a response, tolerating code fences and prose."""
    if text is None:
        return None, False
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text), True
    except (ValueError, TypeError):
        pass
    # Last resort: first {...} block.
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(text[start:end + 1]), True
        except (ValueError, TypeError):
            return None, False
    return None, False


def eval_json_schema(config, response):
    """config: {"fields": {"name": {"equals": X} or {"type": "string"|"number"|"array"|"object"|"boolean"}}}

    Score is the fraction of field checks passed. json_valid reports whether
    the response parsed as JSON at all (used by the Reliability Score's
    structured-output component, independent of field correctness).
    """
    fields = config.get("fields", {})
    data, valid = _extract_json(response or "")
    if not valid or not isinstance(data, dict):
        return {"score": 0.0, "passed": False,
                "detail": "response is not valid JSON object", "json_valid": False}
    type_map = {"string": str, "number": (int, float), "array": list, "object": dict, "boolean": bool}
    total = len(fields) or 1
    passed_checks = 0
    problems = []
    for field, rule in fields.items():
        if field not in data:
            problems.append(f"missing field {field}")
            continue
        value = data[field]
        if "equals" in rule:
            if value == rule["equals"]:
                passed_checks += 1
            else:
                problems.append(f"{field}={value!r} != {rule['equals']!r}")
        elif "type" in rule:
            py = type_map.get(rule["type"])
            if py and isinstance(value, py) and not (rule["type"] != "boolean" and isinstance(value, bool)):
                passed_checks += 1
            else:
                problems.append(f"{field} has wrong type ({type(value).__name__})")
        else:
            passed_checks += 1
    score = passed_checks / total
    return {"score": round(score, 4), "passed": passed_checks == len(fields),
            "detail": "all field checks passed" if not problems else "; ".join(problems),
            "json_valid": True}


def _check_one(check, response):
    ctype = check.get("type")
    text = response or ""
    if ctype == "equals":
        return _norm(text) == _norm(check.get("value", ""))
    if ctype == "includes":
        return check.get("value", "").lower() in text.lower()
    if ctype == "excludes":
        return check.get("value", "").lower() not in text.lower()
    if ctype == "max_words":
        return len(text.split()) <= int(check.get("value", 0))
    if ctype == "min_words":
        return len(text.split()) >= int(check.get("value", 0))
    if ctype == "starts_with":
        return text.strip().lower().startswith(check.get("value", "").lower())
    if ctype == "ends_with":
        return text.strip().lower().endswith(check.get("value", "").lower())
    if ctype == "exact_lines":
        return len([ln for ln in text.splitlines() if ln.strip()]) == int(check.get("value", 0))
    return False


def eval_instruction(config, response):
    checks = config.get("checks", [])
    if not checks:
        return {"score": 0.0, "passed": False, "detail": "no instruction checks configured", "json_valid": None}
    results = [_check_one(c, response) for c in checks]
    score = sum(1 for r in results if r) / len(results)
    failed = [checks[i].get("type") for i, r in enumerate(results) if not r]
    return {"score": round(score, 4), "passed": all(results),
            "detail": "all instruction checks passed" if all(results) else f"failed checks: {failed}",
            "json_valid": None}


EVALUATORS = {
    "exact": eval_exact,
    "contains": eval_contains,
    "numeric": eval_numeric,
    "json_schema": eval_json_schema,
    "instruction": eval_instruction,
}


def evaluate(eval_type, config, response):
    """Run a deterministic evaluator. ai_judge is handled by the runner."""
    fn = EVALUATORS.get(eval_type)
    if fn is None:
        return {"score": 0.0, "passed": False,
                "detail": f"unknown or non-deterministic evaluator: {eval_type}", "json_valid": None}
    return fn(config or {}, response or "")
