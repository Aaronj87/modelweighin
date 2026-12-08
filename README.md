# ModelWeighIn

Benchmark AI models on the work you actually do: run the same practical tasks against local and cloud models, score the outputs, and compare quality, reliability, latency, and cost side by side.

![Python](https://img.shields.io/badge/python-3.12-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Language](https://img.shields.io/badge/language-Python-yellow)
[![CI](https://github.com/Aaronj87/modelweighin/actions/workflows/ci.yml/badge.svg)](https://github.com/Aaronj87/modelweighin/actions/workflows/ci.yml)

![ModelWeighIn scoreboard with the simulated demo leaderboard](docs/screenshots/01-scoreboard.png)

The screenshot above shows the built-in demo. Its models are fictional and every demo figure is labeled SIMULATED in the app. It is there so you can see the full workflow before connecting a real model.

## Overview

Picking a model from a public leaderboard is guesswork: the leaderboard did not test your tasks, your prompts, or your cost constraints, and it says nothing about how a model behaves on your hardware. ModelWeighIn runs a fixed suite of practical business tasks (document analysis, data extraction, classification, JSON generation, summarization, workflow automation, and more) against any set of OpenAI-compatible endpoints, local or cloud, and scores every response with deterministic evaluators: exact and numeric checks, JSON validity, keyword coverage, and format rules. No judge model, so scores are reproducible.

Each model gets a reliability score built from correctness, consistency across repeats, instruction following, JSON validity, and error and timeout rates, with the weights visible and adjustable. The Selector then answers the practical question: for this category of task, which model gives the best measured quality per dollar and per second, and what is the evidence? A router configuration can be exported as YAML for use elsewhere.

## Key features

- **Practical task suite**: 20 built-in tasks across 10 categories, all scored by deterministic evaluators (no LLM judge). Add your own tasks in the UI.
- **Any OpenAI-compatible provider**: local servers (llama.cpp, Ollama, LM Studio style endpoints) and cloud APIs are configured the same way. Providers are stored without API keys; keys are entered per session and never written to the database.
- **Reliability scoring**: a weighted composite (correctness, consistency, instruction following, JSON validity, no errors, no timeouts) with published weights in `settings.json` and the full component breakdown shown per model.
- **Leaderboard and head-to-head**: average score, pass rate, reliability, latency, cost per request, attempts, and errors per model, plus a category-by-category comparison view.
- **Selector and Router**: per-category recommendations backed by the measured evidence, with a value simulator (requests per day to monthly cost) and a router config exportable as YAML.
- **Cost controls**: per-run spending cap (default $1.00), token and cost accounting per attempt, and run cancellation.
- **Hardware panel**: live CPU, RAM, and (when available) GPU sampling of the machine running the benchmark, because local model speed depends on it.
- **Reports and exports**: per-run HTML report and Markdown, JSON, and CSV exports.
- **Simulated demo mode**: one click loads a fully labeled simulated run with four fictional models so the whole product can be explored with no provider at all.

## Installation and Quick Start

Requirements: Python 3.12 (CI uses 3.12) and Git. The only runtime dependency is Flask.

### Linux and macOS

```bash
git clone https://github.com/Aaronj87/modelweighin.git
cd modelweighin
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Or the launcher, which creates the virtualenv on first run:

```bash
bash run.sh
```

### Windows PowerShell

```powershell
git clone https://github.com/Aaronj87/modelweighin.git
cd modelweighin
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Or simply:

```powershell
.\run.ps1
```

Then open **http://127.0.0.1:5003** and click "Load demo data" to explore with the simulated run, or add a provider first.

### Environment variables

| Variable | Required | Purpose |
| --- | --- | --- |
| `MODELWEIGHIN_PORT` | No | Port to bind (default 5003). |

There are no API key environment variables. Provider keys are entered in the UI per session and are never stored in the database or settings files. Defaults for temperature, token limits, timeout, spending cap, and reliability weights live in `settings.json`.

## Using ModelWeighIn

**Explore the demo.** Load the demo data from the header button. The banner makes clear it is simulated: four fictional models, 20 tasks each, full leaderboard, selector evidence, and reports, all computed from scripted responses.

**Add a real provider.** In the Providers tab, add an OpenAI-compatible base URL and model name (a local server such as `http://localhost:11434/v1` works), then enter its key for the session if it needs one.

**Run a benchmark.** In Run benchmark, pick providers and tasks, set repeats, and start. Watch attempts accumulate; cancel any time. The spending cap stops a run before it overspends.

**Decide.** Read the Scoreboard for the overall picture, Head-to-head for category detail, and Selector & Router for the recommendation with its evidence and the monthly cost at your request volume. Export the router YAML if you want to apply the decision in another tool.

## Screenshots

Selector with per-category evidence and value simulation:

![Selector and Router](docs/screenshots/02-selector.png)

Head-to-head category comparison:

![Head-to-head](docs/screenshots/03-head-to-head.png)

The built-in task suite:

![Tasks](docs/screenshots/04-tasks.png)

## Technology stack

- Python 3.12, Flask 3, SQLite
- Vanilla HTML, CSS, and JavaScript frontend
- pytest for tests, GitHub Actions for CI

## Architecture

- `app.py` is the Flask application and REST API.
- `modelweighin/runner.py` executes benchmark runs (with cancellation and spending-cap enforcement). `modelweighin/providers.py` is the OpenAI-compatible chat client. `modelweighin/evaluators.py` holds the deterministic scorers.
- `modelweighin/analytics.py` computes leaderboard, category scores, reliability, selector, and router outputs. `modelweighin/costs.py` handles token and cost accounting, `modelweighin/hardware.py` samples the local machine, and `modelweighin/reports.py` renders run reports.
- `modelweighin/tasks_data.py` is the built-in task suite, `modelweighin/demo.py` builds the simulated demo run, `modelweighin/config.py` loads `settings.json`, and `modelweighin/db.py` is the SQLite layer. `METHODOLOGY.md` documents the scoring in full.
- `examples/` includes a mock OpenAI-compatible server and a sample weigh-in definition for testing without a real model.

## API summary

| Endpoint | Purpose |
| --- | --- |
| `GET /api/bootstrap` | Categories, tasks, providers, and demo state for the UI |
| `POST /api/providers`, `POST /api/providers/<id>/key` | Manage providers and session keys |
| `POST /api/tasks` | Add a custom task |
| `POST /api/runs`, `GET /api/runs`, `GET /api/runs/<id>`, `POST /api/runs/cancel` | Run benchmarks and inspect results |
| `GET /api/leaderboard`, `GET /api/category-scores` | Aggregate results |
| `GET /api/selector`, `GET /api/router`, `GET /api/router.yaml` | Recommendations and router export |
| `POST /api/simulator` | Monthly cost projection for a model at a request volume |
| `GET /api/hardware` | Live local machine sampling |
| `POST /api/demo/load` | Load the simulated demo run |
| `GET /api/export/run/<id>.json` / `.csv`, `GET /api/export/report/<id>.md`, `GET /report/run/<id>` | Exports and reports |

## Running the tests

```bash
python -m pytest -q
```

The suite (32 tests) covers the evaluators, analytics and reliability math, the runner against a mock provider, the demo data, and the HTTP API.

## Security and privacy

- **Local-first**: binds to 127.0.0.1, no accounts, no telemetry. Results live in a local SQLite database (`modelweighin.db`, gitignored).
- **Keys are never stored**: providers are saved without API keys; a key entered in the UI is held for the session only and never written to disk by the app.
- **Spending cap**: every run has a hard cap (default $1.00) enforced by the runner, so a misconfigured benchmark cannot run up a bill.
- **Simulated data is labeled**: demo figures can never be confused with measured results; the UI banner, badges, and API responses all say SIMULATED.
- See [SECURITY.md](SECURITY.md) for the full notes.

## Current limitations

- Evaluators are deterministic checks (exact, numeric, keyword, JSON, format). They cannot grade open-ended writing quality the way a human or a judge model could; tasks are designed around that.
- One benchmark run executes at a time, and results depend on the provider's behavior at run time; repeats and consistency scoring reduce but do not remove variance for real models.
- The demo's perfect and near-perfect scores are scripted. They show the workflow, not any real model's ability.
- Single-user local tool; no scheduling or shared team views.

## License

MIT. See [LICENSE](LICENSE).
