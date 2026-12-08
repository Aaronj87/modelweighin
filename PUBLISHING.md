# Publishing checklist (for when Aaron approves)

Nothing in this project has been published. This file holds the
suggested GitHub metadata so publication is a copy and paste job
later.

## Suggested repository name

**modelweighin**

The project was renamed from "ModelArena AI" to ModelWeighIn on
2026-12-08, before any publication. The original name was already in
use by other products, including a live commercial platform and
same-shape open source projects. A screening of candidate names found
ModelWeighIn clear, and Aaron authorized picking the best safe name.
Suggested repository name: `modelweighin`.

## Suggested repository description

Benchmark AI models on practical business tasks: deterministic
scoring, reliability across repeated runs, local vs cloud cost and
latency, evidence-based model selection, and exportable routing
configs. Local-first, no API key required for the demo.

## Suggested topics

llm, benchmarking, model-evaluation, llmops, ollama, lm-studio,
openai-compatible, local-llm, model-comparison, reliability,
cost-optimization, flask, python, sqlite, open-source

## Before publishing

- [x] Decide the final name and rename the project folder, package,
      and UI strings. Done 2026-12-08: ModelArena AI became
      ModelWeighIn.
- [ ] Record real screenshots into docs/screenshots/ and update the
      README (the README currently describes the running app in text
      only; no screenshots are included yet).
- [ ] Record the animated demo GIF (load demo data, open the
      scoreboard, run the selector) and link it in the README.
- [ ] Optional: deploy the demo to free static/server hosting if
      practical at the time (the app needs its small Flask backend,
      so a free Python host or a screenshot/GIF may be the realistic
      option; do not claim a live demo that does not exist).
- [ ] Run the full test suite one more time.
- [ ] Confirm no keys, local data, or databases are in the repo
      (.gitignore covers .venv, secrets.local.json, modelweighin.db).
- [ ] Get Aaron's explicit approval to publish.
