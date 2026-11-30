# SLM Forge build plan (v2, Argus first)

Full plan: https://claude.ai/artifact/4qgPv43bSNHLfA5qoCxnQv (the living document; this file is the repo copy of the essentials).

## Direction
SLM Forge tests **the AI inside a product, not the product**. It answers "is this model good enough for this step of an AI agent's job?", scored by product outcomes: did the generated test run, did it catch the planted bug, did a heal hide a real bug. It is a **plug-in** for DeepEval and Promptfoo (RAGAS reused for documents), not another eval framework. See `docs/design/framework-integrations.md` and `docs/design/evaluation-rigor.md`.

## Goal of v1
Run a justified set of small local models (≤4B) through Argus's stages on fixture apps with known answers, with enough cases and repeats to report confidence intervals and tail measures (pass^k, p95), and show the result as a DeepEval run and a Promptfoo model matrix: "Which small model can run which Argus stage, how reliably."


## Argus evaluation
| Stage | Metric | Scored against |
| --- | --- | --- |
| Discover | Flow recall and precision | Fixture's known flow list |
| Generate | Valid test rate; assertion coverage | Exported test runs and passes on the healthy app |
| Heal | Heal success rate | Planted cosmetic breaks fixed within 3 attempts |
| Heal | **False-heal rate (headline)** | Planted real bugs that end up reported as passing |
| All | Latency, tokens, cost | Argus run data and Langfuse traces |

Fixtures: TodoMVC, 2 small demo apps we write (each with planted cosmetic breaks and planted real bugs), 1 public demo app. Each fixture has a versioned answer key in `targets/argus/fixtures/`.

## Phases (about 8 to 10 hrs/week)
- **Phase 0 (week 0):** TCS contract check; open vs private decision; repo, CI (hosted Linux + self-hosted Mac Mini `ollama` runner). Gate: both CI lanes green.
- **Phase 1 (week 1):** `docs/design/eval-harness.md`: target schema, result schema, metrics, report layout; fresh-context review. Gate: reviewed design.
- **Phase 2 (week 2):** fixture apps, answer keys, planted breaks and bugs; `targets/argus/target.yaml`. Gate: versioned answer keys.
- **Phase 3 (weeks 3 to 4):** target runner starts Argus in Docker with a model per tier, calls discover/generate/heal, stores results. Gate: 3 local + 1 cloud run unattended; re-run gives same scores.
- **Phase 3b:** evaluation rigor: candidate set v1, repeats, pass^k, CIs, p95. **Phase 2b:** seeded fixtures against contamination.
- **Phase 4 (week 5):** results through DeepEval and Promptfoo; `forge report` removed after parity. Gate: a matrix fit for the Argus README.
- **Phase 5 (week 6):** show it, publish if cleared, decide go/change/stop.
- **Then, if tokens allow:** BFSI document pack (JSON field extraction, synthetic + public documents, judge-agreement check).

## Later
Consistency metric, `forge compare` and PR regression comments, cost per 1,000 runs, more targets and packs, web UI.
