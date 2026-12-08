# Benchmark methodology and scoring

## Principles

- **Identical conditions.** Every selected model receives the same
  prompt text, temperature, and max-token setting for a run. The run
  record stores the model identifier, sampling parameters, suite
  version, spending cap, and timestamps so a run can be reproduced or
  audited later.
- **Deterministic first.** Scoring uses deterministic evaluators
  wherever the task allows it. An LLM judge is optional, off by
  default, never used for demo data, and its scores are labeled
  AI-judged and advisory.
- **Measured vs projected.** Numbers from executed runs are *measured*
  (with costs *estimated* from configured prices). Numbers from the
  Cost Simulator are *projected* and labeled PROJECTED. The two are
  never mixed in one figure.
- **Simulated is labeled.** Demo data uses fictional models and
  scripted responses. It is stored with `simulated=1` and badged in
  the UI, exports, and reports.

## Evaluators

| Type | What it checks | Score |
|---|---|---|
| `exact` | Normalized (trimmed, whitespace-collapsed, case-insensitive by default) equality with the expected answer | 1 or 0 |
| `contains` | All required substrings present, no forbidden substrings | Fraction of required found; 0 if a forbidden string appears |
| `numeric` | The last number in the response within an absolute tolerance of the expected value | 1 or 0 |
| `json_schema` | Response parses as a JSON object; per-field `equals` or `type` checks | Fraction of field checks passed; JSON validity is also reported separately |
| `instruction` | A list of checks: `equals`, `includes`, `excludes`, `max_words`, `min_words`, `starts_with`, `ends_with`, `exact_lines` | Fraction of checks passed |
| `ai_judge` | Optional: a configured judge provider scores 0-1 against the task | Subjective; labeled AI-judged with stated limitations; tasks are unscored when no judge is configured |

A result's *quality score* is the evaluator score (0 to 1). *Passed*
means score criteria fully met for that evaluator (for partial-credit
evaluators, all checks passed).

## Tokens and cost

- If the provider returns a usage block, its prompt/completion token
  counts are used.
- If not, tokens are **estimated** at roughly 4 characters per token
  and the result row is flagged `tokens_estimated=1` and shown as
  estimated in the UI.
- Cost per request = (prompt_tokens x price_in + completion_tokens x
  price_out) / 1,000,000, using the provider's configured prices
  (USD per 1M tokens). Costs are estimates, never reconciled against
  an invoice. Local providers are normally priced at 0, so their
  measured API cost is $0; hardware and electricity are excluded
  unless entered in the Cost Simulator.

## Reliability Score

A 0-100 score per model, computed from that model's stored results.
Components (each 0 to 1):

| Component | Definition | Default weight |
|---|---|---|
| correctness | Mean evaluator score over completed (non-error) attempts | 0.35 |
| instruction_following | Pass rate on tasks whose evaluator is `instruction` | 0.15 |
| json_validity | Fraction of `json_schema` task responses that parsed as valid JSON, regardless of field correctness | 0.15 |
| no_errors | 1 - (error results / all attempts) | 0.15 |
| no_timeouts | 1 - (timeout results / all attempts) | 0.05 |
| consistency | Per task with 2+ completed repeats: fraction of repeats equal to the modal normalized response; averaged over such tasks | 0.15 |

Components with no data (for example, no JSON tasks were run) are
dropped and the remaining weights renormalized, so the score always
reflects what was actually measured. Weights live in `settings.json`
(`reliability_weights`) and can be changed; the components and the
weights actually used are shown next to every score. The score
rewards *repeatable, well-formed, error-free* behavior; a model can
score high on correctness and still lose reliability points for
inconsistent repeats or invalid JSON.

## Smart Model Selector

For a chosen category, the selector aggregates each model's measured
results in that category (mean score, mean cost per request, mean
latency, sample count), normalizes cost and latency against the worst
candidate, and combines them with the user's quality/cost/speed
weights. The full evidence table is always shown with the pick. With
no data for the category, the selector returns no recommendation and
says why.

## Model Router

For each category, the provider with the highest mean evaluator score
wins (ties break to lower mean cost). The export (JSON/YAML) includes
the evidence (score, pass rate, cost, latency, samples) and the
generation date. It is a starting point for a routing config, not a
production guarantee.

## Known limitations

- Runs are sequential by design (concurrency limit 1) to keep local
  hardware measurements and API spend predictable; this makes large
  suites slower than parallel tools.
- Token estimation (when usage is not reported) is approximate.
- One machine's latency numbers do not transfer to other hardware or
  networks; local results are valid for the machine that produced
  them, which is the point of the tool.
- The built-in suite is small (10 tasks). It is a starting point for
  comparing models on representative business work, not a
  comprehensive capability measure. Add your own tasks for decisions
  that matter.
