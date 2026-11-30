# SLM Forge build plan (v2, Argus first)

Full plan: https://claude.ai/artifact/4qgPv43bSNHLfA5qoCxnQv (the living document; this file is the repo copy of the essentials).

## Goal of v1
A CLI that runs 3 local models (plus 1 cloud reference) through Argus's stages on fixture apps with known answers, and produces a one-page report: "Which local model can run which Argus stage."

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
- **Phase 4 (week 5):** `forge report` PDF: stage-by-model table, false-heal rate, 5 worst failures with traces, reproducibility block. Gate: report fit for the Argus README.
- **Phase 5 (week 6):** show it, publish if cleared, decide go/change/stop.
- **Then, if tokens allow:** BFSI document pack (JSON field extraction, synthetic + public documents, judge-agreement check).

## Later
Consistency metric, `forge compare` and PR regression comments, cost per 1,000 runs, more targets and packs, web UI.
