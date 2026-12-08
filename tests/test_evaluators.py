from modelweighin import evaluators as ev
from modelweighin.costs import estimate_cost, estimate_tokens


# ---------- exact ----------
def test_exact_match_normalizes_case_and_space():
    out = ev.evaluate("exact", {"expected": "billing"}, "  Billing \n")
    assert out["passed"] and out["score"] == 1.0


def test_exact_mismatch():
    out = ev.evaluate("exact", {"expected": "billing"}, "technical")
    assert not out["passed"] and out["score"] == 0.0


# ---------- contains ----------
def test_contains_partial_credit():
    out = ev.evaluate("contains", {"required": ["trigger", "action", "notification"]},
                      "The trigger starts an action.")
    assert out["score"] == round(2 / 3, 4) and not out["passed"]


def test_contains_forbidden_zeroes():
    out = ev.evaluate("contains", {"required": ["hello"], "forbidden": ["secret"]},
                      "hello, here is a secret")
    assert out["score"] == 0.0 and not out["passed"]


def test_contains_all_found():
    out = ev.evaluate("contains", {"required": ["return a + b"]}, "def add(a, b):\n    return a + b")
    assert out["passed"] and out["score"] == 1.0


# ---------- numeric ----------
def test_numeric_with_currency_and_commas():
    out = ev.evaluate("numeric", {"expected": 1248.50, "tolerance": 0.01}, "Total: $1,248.50")
    assert out["passed"]


def test_numeric_uses_last_number():
    out = ev.evaluate("numeric", {"expected": 17, "tolerance": 0}, "24 / 6 = 4, times 4 is 16, plus 1 gives 17")
    assert out["passed"]


def test_numeric_out_of_tolerance():
    out = ev.evaluate("numeric", {"expected": 17, "tolerance": 0}, "15")
    assert not out["passed"]


def test_numeric_no_number():
    out = ev.evaluate("numeric", {"expected": 17, "tolerance": 0}, "I do not know")
    assert not out["passed"] and out["score"] == 0.0


# ---------- json_schema ----------
def test_json_schema_valid_and_fields():
    out = ev.evaluate("json_schema",
                      {"fields": {"name": {"equals": "Maria Chen"}, "city": {"equals": "Austin"}}},
                      '{"name": "Maria Chen", "city": "Austin"}')
    assert out["passed"] and out["json_valid"] is True and out["score"] == 1.0


def test_json_schema_invalid_json_flagged():
    out = ev.evaluate("json_schema",
                      {"fields": {"priority": {"equals": "high"}}},
                      '{"title": "x", "priority": "high"')
    assert out["json_valid"] is False and out["score"] == 0.0 and not out["passed"]


def test_json_schema_fenced_and_type_check():
    out = ev.evaluate("json_schema",
                      {"fields": {"title": {"type": "string"}, "priority": {"equals": "high"}}},
                      'Here you go:\n```json\n{"title": "DB down", "priority": "high"}\n```')
    assert out["passed"] and out["json_valid"] is True


def test_json_schema_wrong_value_partial():
    out = ev.evaluate("json_schema",
                      {"fields": {"title": {"type": "string"}, "priority": {"equals": "high"}}},
                      '{"title": "DB down", "priority": "low"}')
    assert out["json_valid"] is True and out["score"] == 0.5 and not out["passed"]


# ---------- instruction ----------
def test_instruction_all_checks():
    cfg = {"checks": [{"type": "includes", "value": "apolog"},
                      {"type": "includes", "value": "refund"},
                      {"type": "max_words", "value": 80}]}
    out = ev.evaluate("instruction", cfg, "We apologize for the delay and will refund you.")
    assert out["passed"] and out["score"] == 1.0


def test_instruction_equals_and_word_limit():
    cfg = {"checks": [{"type": "equals", "value": "READY"}]}
    assert ev.evaluate("instruction", cfg, "READY")["passed"]
    assert not ev.evaluate("instruction", cfg, "Ready! I am ready to help.")["passed"]
    cfg2 = {"checks": [{"type": "max_words", "value": 3}]}
    assert not ev.evaluate("instruction", cfg2, "one two three four")["passed"]


# ---------- costs ----------
def test_cost_math_hand_checked():
    # 1M prompt tokens at $2.50/1M + 500k completion at $10/1M = 2.50 + 5.00
    assert estimate_cost(1_000_000, 500_000, 2.50, 10.00) == 7.50
    assert estimate_cost(0, 0, 2.50, 10.00) == 0.0
    # 1000 prompt at $0.15/1M + 1000 completion at $0.60/1M = 0.00015 + 0.0006
    assert abs(estimate_cost(1000, 1000, 0.15, 0.60) - 0.00075) < 1e-12


def test_estimate_tokens():
    assert estimate_tokens("") == 0
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("a" * 400) == 100
