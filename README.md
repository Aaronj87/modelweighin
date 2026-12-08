# ModelWeighIn

> Renamed 2026-12-08. This project was originally called "ModelArena
> AI". That name was already heavily used by other products, so the
> project was renamed to ModelWeighIn before any publication.

**Benchmark AI models on the work you actually do.** ModelWeighIn runs
identical practical tasks across local and cloud models, scores the
answers deterministically, and tracks quality, reliability, latency,
and cost - so you can pick the right model for each kind of task from
your own measurements, not from a generic leaderboard.

When you run the app and load the demo data, the web UI shows a
leaderboard and model cards for the fictional demo models, a
cost-vs-quality scatter, a per-category capability radar, score
trends, and run history, plus tabs for head-to-head comparisons, the
Smart Model Selector, the cost simulator, providers, and running new
benchmarks. All demo results are badged SIMULATED: the demo models are
fictional, their responses are scripted, and the demo scores are not
measured performance of any real model.

## Why

Public leaderboards rank models on someone else's tasks. Businesses
need different answers: Which model extracts our invoices correctly?
Which one follows formatting instructions every time, not just once?
When is the free local model on our own hardware good enough, and when
does the expensive cloud model actually earn its price? ModelWeighIn
answers those questions with repeatable local tests.

## Features

- **Business Task Weigh-In**: a built-in suite of 10 practical tasks
  (coding fix, invoice reading, data extraction, customer service,
  workflow automation, structured JSON, math, instruction following,
  classification, agent tool selection), plus your own custom tasks
  and suites created in the UI.
- **Deterministic evaluators**: exact match, required/forbidden
  content, numeric tolerance, JSON schema and field checks, and
  instruction checks (word limits, required phrases, exact output).
  No LLM judge needed. An optional AI judge exists, is off by
  default, and is always labeled subjective.
- **Any OpenAI-compatible endpoint**: OpenAI, OpenRouter, Ollama,
  LM Studio, llama.cpp server, vLLM. One wire format, no vendor SDKs.
- **Local vs cloud**: providers are tagged local or cloud; local CPU
  and RAM are shown live (GPU only when `nvidia-smi` is present);
  local API cost is $0 with optional hardware costing in the
  simulator.
- **Reliability Score**: a transparent 0-100 score per model built
  from correctness, instruction following, JSON validity, error and
  timeout rates, and consistency across repeated runs. Components
  and weights are shown, and weights are configurable. See
  `METHODOLOGY.md`.
- **Smart Model Selector**: pick a category and your quality/cost/
  speed priorities; get a recommendation backed by the actual
  measured evidence table - or an honest "no data yet."
- **Intelligent Model Router**: per-category winners exported as a
  JSON or YAML routing configuration with the evidence attached.
- **AI Cost Simulator**: projected daily/monthly/annual cost per
  model from your expected volume, clearly labeled PROJECTED and
  kept separate from measured costs.
- **Head-to-head comparisons**: side-by-side responses per task with
  scores, latency, and cost, plus an optional blind mode that hides
  model names until you reveal them.
- **Dashboards**: leaderboard, model cards, cost-vs-quality scatter,
  per-category capability radar, score trends, run history.
- **Exports and reports**: run results as JSON/CSV and a printable
  evaluation report (Markdown or HTML) with methodology and
  evidence-based recommendations.
- **Spending safety**: estimated spending cap checked before and
  during every run, per-request timeouts, sequential execution, and
  a working cancel button.
- **Demo mode**: one click loads a fully labeled simulated dataset
  (fictional models, scripted responses) demonstrating a small local
  model beating a big cloud model on simple extraction, the cloud
  model winning at reasoning, invalid JSON, a timeout, a provider
  error, and repeat inconsistency. No API keys, no network.

## Quickstart

```bash
bash run.sh         # creates .venv, installs dependencies, starts the app
```

On Windows, use PowerShell instead:

```powershell
.\run.ps1           # creates .venv, installs dependencies, starts the app
```

Windows note: `run.ps1` mirrors `run.sh` for native PowerShell. If
script execution is blocked, run it with
`powershell -ExecutionPolicy Bypass -File .\run.ps1`, or use WSL and
follow the `bash run.sh` instructions above.

Then open http://127.0.0.1:5003 and click **Load demo data** to see
everything working with simulated data. To benchmark real models, add
a provider (Providers tab) pointing at any OpenAI-compatible
endpoint, then start a run (Run benchmark tab).

Requirements: Python 3.10+. Dependencies: Flask only (pytest for
tests). Storage: a single local SQLite file.

## Connecting providers

| Provider | Base URL | Notes |
|---|---|---|
| Ollama | `http://localhost:11434/v1` | Any model you have pulled locally. ModelWeighIn never downloads models for you. |
| LM Studio | `http://localhost:1234/v1` | Serves the model loaded in LM Studio. |
| llama.cpp / vLLM | your server URL + `/v1` | OpenAI-compatible mode. |
| OpenAI | `https://api.openai.com/v1` | Set the key env var name (for example `OPENAI_API_KEY`). |
| OpenRouter / other clouds | their `/v1` URL | Any OpenAI-compatible endpoint works the same way. |

API keys are resolved from environment variables (or the gitignored
`secrets.local.json` if you paste one into the UI). They are never
stored in the database, shown back, logged, or exported. See
`SECURITY.md`.

## Architecture

```
Browser (vanilla JS + SVG charts)
        |  HTTP/JSON
Flask app (app.py)
        |
        +-- runner.py     sequential runs, spending cap, cancel
        +-- providers.py  OpenAI-compatible client (stdlib)
        +-- evaluators.py deterministic scoring
        +-- analytics.py  reliability, selector, router, simulator
        +-- demo.py       simulated dataset (labeled)
        +-- db.py         SQLite: providers, tasks, runs, results
```

See `docs/architecture.svg` for the diagram and `METHODOLOGY.md` for
scoring formulas, the Reliability Score definition, and limitations.

## Tests

```bash
.venv/bin/python -m pytest tests/ -q
```

The suite covers every evaluator, cost math (hand-checked), the
Reliability Score on known data, selector/router behavior, the demo
dataset's designed outcomes, API-key non-persistence, and full runs
against a local mock OpenAI-compatible server (success, invalid JSON,
timeout, spending-cap refusal and mid-run stop, cancellation). No
test touches a real API.

## Limitations

- Runs are sequential by design; large suites take longer than
  parallel tools.
- Token counts are estimated (and labeled) when a provider returns
  no usage block.
- The built-in suite is a small, representative starting point, not
  a comprehensive capability benchmark.
- Latency for local models reflects the machine running ModelWeighIn.
- The optional AI judge is subjective and can be wrong; deterministic
  evaluators are recommended for decisions.

## License

MIT. See `LICENSE`.

## Project status

Local pre-publication project. Nothing has been published. See
`PUBLISHING.md` for the publication checklist and `RESEARCH.md` for
the competitive analysis.
