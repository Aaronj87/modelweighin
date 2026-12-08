# Security and privacy

## API keys

- Keys are **never** stored in the SQLite database, written to logs,
  included in exports or reports, or sent back to the browser after
  entry.
- A provider row stores only the *name* of an environment variable
  (for example `OPENAI_API_KEY`). At run time the key is resolved from
  the process environment, or from `secrets.local.json` in the
  project folder if the user pasted a key into the UI.
- `secrets.local.json` is created with owner-only permissions (0600)
  and is listed in `.gitignore`. Do not commit it. Environment
  variables are the recommended option for anything shared.
- The test suite includes a regression test asserting that a fake key
  used in a run appears nowhere in the database file or any export.

## Data

- Everything is local: one SQLite file (`modelweighin.db`, gitignored).
  ModelWeighIn makes network calls only to the provider endpoints you
  configure, only when you start a run (or configure an AI judge and
  run a judge-scored task).
- Benchmark prompts are sent to the configured provider, exactly like
  using that provider directly. Do not put secrets or personal data
  in benchmark prompts unless you accept sending them to that
  provider.
- Responses are stored verbatim in the local database so results can
  be inspected and compared. Delete `modelweighin.db` to erase all
  history.

## Spending safety

- Every run has an estimated spending cap (default $1.00). The run is
  refused before any request if the up-front estimate exceeds the
  cap, and stopped mid-run if actual estimated spend passes it.
- Runs are sequential, timeouts are enforced per request, and a run
  can be cancelled from the UI.
- ModelWeighIn never downloads models and never starts a run on its
  own. Demo mode makes no network calls at all.

## Demo data

Demo models are fictional and their responses are scripted. Demo runs
are stored flagged as simulated and are labeled in the UI, exports,
and reports. They must never be quoted as real model performance.

## Reporting issues

This is a local pre-publication project. Report security concerns to
the repository owner directly.
