# Research: competing platforms and where ModelArena differs

Written 2026-12-08, before and during the build. Only differentiation
that the shipped code actually delivers is claimed in the final column.

## The field

| Platform | What it does | Limits ModelArena addresses |
|---|---|---|
| **LM Arena (Arena, formerly Chatbot Arena)** | Crowdsourced blind head-to-head human voting; Bradley-Terry/Elo leaderboards across ~400 models and many categories. The reference for "which model do people prefer." | Preference is not task success. It does not run *your* tasks, does not measure your local hardware, and prompts may be shared for research. |
| **Artificial Analysis** | Independent automated benchmarking: composite Intelligence Index, measured speed (tokens/s, time to first token), and price across API providers. | Their tasks and their endpoints, not yours. No local-model-on-your-machine measurement, no custom suites, no routing export. |
| **OpenRouter** | Unified API gateway plus usage rankings and per-provider price/latency stats from its own production traffic. | A middleman (with markup) whose stats describe its traffic, not controlled, repeatable tests on your tasks. |
| **Promptfoo** | Open-source CLI for test-driven prompt/model evaluation: YAML test cases, assertions, LLM-as-judge, CI integration, red-teaming. Very close in spirit. | CLI/CI-first; no persistent local leaderboard UI, no reliability/consistency score across repeats, no local-vs-cloud cost simulator or routing-table generator. |
| **lm-evaluation-harness (EleutherAI)** | Standard academic benchmark runner (MMLU, GSM8K, etc.) behind the HF Open LLM Leaderboard. | Academic tasks, heavyweight, no business-task focus, no cost/reliability/router layer. |
| **HELM (Stanford)** | Holistic academic evaluation across scenarios and metrics. | Research framework, not a practical small-team tool; no local cost simulation or provider ops. |
| **HF Open LLM Leaderboard** | Reproducible academic scores for open-weight models. | Fixed public benchmarks only; says nothing about your tasks, your hardware, or API cost. |

## Honest differentiation (all implemented and tested in this repo)

1. **Your tasks, not leaderboard tasks.** A built-in Business Task Arena
   suite (coding fix, invoice reading, extraction, customer service,
   automation planning, JSON generation, math, instruction following,
   classification, tool selection) plus user-created tasks/suites, all
   scored by deterministic evaluators (exact / contains / numeric /
   JSON schema / instruction checks). No LLM judge is needed; an
   optional one exists and is labeled subjective.
2. **Local vs cloud on your machine.** Any OpenAI-compatible endpoint
   (Ollama, LM Studio, llama.cpp, vLLM, OpenAI, OpenRouter) with a
   local/cloud tag, live local CPU/RAM readout, and $0-API-cost local
   accounting with an optional hardware rate.
3. **Reliability as a first-class, transparent score.** Repeated runs
   feed a documented Reliability Score (correctness, instruction
   following, JSON validity, error rate, timeout rate, response
   consistency) with visible components and configurable weights.
   Nobody above publishes an equivalent per-model consistency score
   from your own repeated tests.
4. **Evidence-based selection and routing.** The Smart Model Selector
   recommends only from results actually in your database and shows
   the evidence; the Router exports a per-category routing table
   (JSON/YAML) a developer can start from.
5. **Cost simulation separated from measurement.** Projected costs are
   labeled PROJECTED everywhere and never mixed with measured run costs.
6. **Zero-config, honestly labeled demo.** One click loads a simulated
   dataset (fictional models, scripted responses) that exercises every
   feature; simulated data is badged in the UI, exports, and reports,
   and never uses real commercial model names.

## What ModelArena is not

Not a public leaderboard, not a preference-voting arena, not an API
gateway, and not a replacement for Promptfoo in CI or lm-eval-harness
for academic benchmarks. It is a local, practical decision tool: which
model should *you* use for *this* kind of task, at what cost, and how
reliably - answered from measurements you ran yourself.
