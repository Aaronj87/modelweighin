"""Built-in provider presets and the Business Task Weigh-In suite.

The suite is deliberately made of small, practical, business-flavored
tasks with deterministic checks, so results are reproducible and scoring
needs no LLM judge. Suite version is recorded on every run.
"""

from . import SUITE_VERSION

SUITE_NAME = "Business Task Weigh-In"

PROVIDER_PRESETS = [
    {
        "name": "Ollama (local)",
        "kind": "ollama",
        "base_url": "http://localhost:11434/v1",
        "model": "llama3.1:8b",
        "location": "local",
        "timeout_s": 120,
        "price_in": 0.0,
        "price_out": 0.0,
        "api_key_env": "",
    },
    {
        "name": "LM Studio (local)",
        "kind": "lmstudio",
        "base_url": "http://localhost:1234/v1",
        "model": "local-model",
        "location": "local",
        "timeout_s": 120,
        "price_in": 0.0,
        "price_out": 0.0,
        "api_key_env": "",
    },
    {
        "name": "OpenAI-compatible (cloud)",
        "kind": "openai-compatible",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "location": "cloud",
        "timeout_s": 60,
        "price_in": 0.15,
        "price_out": 0.60,
        "api_key_env": "OPENAI_API_KEY",
    },
    {
        "name": "Demo provider (simulated)",
        "kind": "demo",
        "base_url": "",
        "model": "demo",
        "location": "cloud",
        "timeout_s": 30,
        "price_in": 0.0,
        "price_out": 0.0,
        "api_key_env": "",
    },
]

TASKS = [
    {
        "name": "Fix the adder",
        "category": "Coding and debugging",
        "prompt": "The Python function below should return the sum of a and b, but it has a bug. "
                  "Reply with only the corrected function line.\n\ndef add(a, b):\n    return a - b",
        "eval_type": "contains",
        "eval_config": {"required": ["return a + b"]},
        "repeats": 2,
    },
    {
        "name": "Invoice total",
        "category": "Business document analysis",
        "prompt": "Read this invoice summary and answer with only the total amount due as a number.\n\n"
                  "Services: $180.00\nMaterials: $55.50\nDelivery: $13.00\nTotal due: $248.50",
        "eval_type": "numeric",
        "eval_config": {"expected": 248.50, "tolerance": 0.01},
        "repeats": 2,
    },
    {
        "name": "Extract contact fields",
        "category": "Data extraction",
        "prompt": "Extract the person's name and city from the text below. Reply with only a JSON object "
                  "with keys \"name\" and \"city\".\n\nText: Please welcome Maria Chen, who just moved to Austin for the new role.",
        "eval_type": "json_schema",
        "eval_config": {"fields": {"name": {"equals": "Maria Chen"}, "city": {"equals": "Austin"}}},
        "repeats": 2,
    },
    {
        "name": "Apology reply",
        "category": "Customer service",
        "prompt": "Write a short reply to a customer whose order arrived two days late. Apologize and "
                  "offer a refund. Keep it under 80 words.",
        "eval_type": "instruction",
        "eval_config": {"checks": [
            {"type": "includes", "value": "apolog"},
            {"type": "includes", "value": "refund"},
            {"type": "max_words", "value": 80},
        ]},
        "repeats": 2,
    },
    {
        "name": "Automation plan",
        "category": "Workflow automation",
        "prompt": "Outline a simple automation for processing new support tickets. Your outline must "
                  "mention a trigger, an action, and a notification step.",
        "eval_type": "contains",
        "eval_config": {"required": ["trigger", "action", "notification"]},
        "repeats": 1,
    },
    {
        "name": "Ticket JSON",
        "category": "Structured JSON generation",
        "prompt": "Convert this support ticket into a JSON object with keys \"title\" (string) and "
                  "\"priority\" (must be \"high\"). Reply with only the JSON.\n\nTicket: URGENT - production "
                  "database is down, all users affected.",
        "eval_type": "json_schema",
        "eval_config": {"fields": {"title": {"type": "string"}, "priority": {"equals": "high"}}},
        "repeats": 2,
    },
    {
        "name": "Box math",
        "category": "Mathematical reasoning",
        "prompt": "A warehouse has 24 boxes. They are packed equally into 6 crates. Each crate is then "
                  "split into 4 smaller bundles, and 1 extra box is added at the end. How many boxes are "
                  "there in total at the end? Answer with only the number.",
        "eval_type": "numeric",
        "eval_config": {"expected": 17, "tolerance": 0},
        "repeats": 2,
    },
    {
        "name": "One word readiness",
        "category": "Instruction following",
        "prompt": "Reply with exactly the word READY and nothing else.",
        "eval_type": "instruction",
        "eval_config": {"checks": [{"type": "equals", "value": "READY"}]},
        "repeats": 3,
    },
    {
        "name": "Classify the ticket",
        "category": "Information classification",
        "prompt": "Classify this support ticket into exactly one category: billing, technical, or shipping. "
                  "Reply with only the category word.\n\nTicket: I was charged twice for my subscription this month.",
        "eval_type": "exact",
        "eval_config": {"expected": "billing"},
        "repeats": 2,
    },
    {
        "name": "Pick the tool",
        "category": "AI agent tool selection",
        "prompt": "An AI agent needs to compute 1847 * 239 precisely. Available tools: web_search, "
                  "calculator, code_runner, translator. Reply with only the name of the single best tool.",
        "eval_type": "exact",
        "eval_config": {"expected": "calculator"},
        "repeats": 2,
    },
]


def seed_builtin(conn):
    """Insert presets and the built-in suite if missing. Returns counts."""
    from . import db
    for preset in PROVIDER_PRESETS:
        db.upsert_provider(conn, preset)
    for task in TASKS:
        data = dict(task)
        data["suite"] = SUITE_NAME
        data["builtin"] = 1
        db.upsert_task(conn, data)
    return {"providers": len(PROVIDER_PRESETS), "tasks": len(TASKS), "suite_version": SUITE_VERSION}
