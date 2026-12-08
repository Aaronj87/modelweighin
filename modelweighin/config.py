"""Settings and secret handling.

Settings come from settings.json next to the project root (no secrets in
it). API keys are NEVER stored in the SQLite database, in logs, or in
exports. A provider row stores only the *name* of an environment variable;
the key itself is resolved at run time from the process environment or
from secrets.local.json (gitignored, created only if the user pastes a
key into the UI).
"""

import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS_PATH = os.path.join(BASE_DIR, "settings.json")
SECRETS_PATH = os.path.join(BASE_DIR, "secrets.local.json")
DB_PATH = os.environ.get("MODELWEIGHIN_DB", os.path.join(BASE_DIR, "modelweighin.db"))

DEFAULT_SETTINGS = {
    # Reliability Score weights (see METHODOLOGY.md). Components with no
    # data are dropped and the remaining weights renormalized.
    "reliability_weights": {
        "correctness": 0.35,
        "instruction_following": 0.15,
        "json_validity": 0.15,
        "no_errors": 0.15,
        "no_timeouts": 0.05,
        "consistency": 0.15,
    },
    "default_spending_cap_usd": 1.00,
    "default_timeout_s": 60,
    "default_max_tokens": 512,
    "default_temperature": 0.0,
}


def load_settings():
    settings = json.loads(json.dumps(DEFAULT_SETTINGS))
    if os.path.exists(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as fh:
                override = json.load(fh)
            for key, value in override.items():
                if isinstance(value, dict) and isinstance(settings.get(key), dict):
                    settings[key].update(value)
                else:
                    settings[key] = value
        except (ValueError, OSError):
            pass
    return settings


def _load_secrets_file():
    if os.path.exists(SECRETS_PATH):
        try:
            with open(SECRETS_PATH, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {}
        except (ValueError, OSError):
            return {}
    return {}


def get_api_key(env_name):
    """Resolve an API key by environment-variable name. Never logged."""
    if not env_name:
        return None
    if os.environ.get(env_name):
        return os.environ[env_name]
    return _load_secrets_file().get(env_name)


def save_api_key(env_name, key):
    """Persist a key to the gitignored local secrets file (mode 0600).

    Returns the env var name. The key is never written to the database.
    """
    if not env_name or not key:
        raise ValueError("env_name and key are required")
    secrets = _load_secrets_file()
    secrets[env_name] = key
    tmp = SECRETS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(secrets, fh)
    os.chmod(tmp, 0o600)
    os.replace(tmp, SECRETS_PATH)
    return env_name
