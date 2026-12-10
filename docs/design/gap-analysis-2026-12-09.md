# Gap analysis: evaluation harness (9 Dec 2026)

Status: snapshot. Written while rewriting [eval-harness.md](eval-harness.md) to v2. Each gap has a roadmap ID where one exists; new IDs are marked *new*.

## Summary

The harness is further along than the Phase 1 plan suggests. The collector, store, schema v1, outcome metrics, fake bridge, shop-lite fixture and both framework integrations exist and are tested. What is missing is mostly in **Phase 3b (rigor)** and in **metric edge cases**: several rates quietly return `0.0` when they have no data, errors are counted inconsistently, and nothing yet computes confidence intervals, p95 latency or "insufficient evidence" from a run. Those are the gaps that would let a weak result look like a measured one.

## What exists (verified in code, 9 Dec)

| Area | Where | State |
| --- | --- | --- |
| Target schema | `src/forge/targets/__init__.py` | Working; validated by `forge target validate` |
| Answer-key schema + hash | `src/forge/answer_key.py` | Working; cross-references checked |
| Bridge client + protocol | `src/forge/bridge.py`, `targets/argus/bridge.py` | Working; used in the first live run |
| Fake bridge for tests | `tests/fakes/fake_bridge.py` | Working; "good" and "sloppy" models |
| Collector (`forge run`) | `src/forge/runner.py` | Working; resumable, budget guard; no `--repeat` |
| Result store + schema v1 | `src/forge/store.py`, `src/forge/schema.py` | Working; validates on write; v0 rows load |
| Per-stage metrics | `src/forge/metrics/{flows,specs,heal}.py` | Working; pure functions, tested |
| Framework-neutral cases | `src/forge/cases.py` | Working; feeds DeepEval and Promptfoo |
| Tail statistics | `src/forge/stats.py` | Working; **not called by anything yet** |
| Fixtures | `shop-lite` (3 cosmetic + 3 bug), `todomvc` (discover/generate only) | Working; self-test in CI |
| `forge report` | `src/forge/report/markdown.py` | Working; **frozen** by decision |

## Gaps, by severity

### Critical: a number could mislead

| # | Gap | Evidence | Fix | ID |
| --- | --- | --- | --- | --- |
| G1 | **Errors are inside the false-heal denominator.** A crashed bug case counts as "caught", which lowers the false-heal rate. `score_heal` and `cases.summarize` both divide by all bug cases; the roadmap and integrations doc say errors are excluded. | `metrics/heal.py`, `cases.py:summarize`, `tests/unit/test_cases.py::test_error_rows_fail_but_are_not_false_heals` (1 error → 0.0) | Aggregates exclude errors from every rate's denominator and report `error_rate` beside it. Legacy functions unchanged until the decision is accepted. | P3-10, this PR |
| G2 | **Empty denominators score 0.0, not "no data".** llama3.2:3b wrote 0 specs in the first run and got a 0% valid-spec rate, which reads as measured. Same for heal with no cases. | `metrics/specs.py`, `metrics/heal.py`, first-run finding 3 | Aggregates return `rate = None` and evidence `none`. | this PR |
| G3 | **No confidence intervals or minimum-evidence label anywhere in output.** `forge.stats` exists but nothing calls it. 0 false heals in 3 cases has a 95% upper bound of 56%. | `stats.py` has no callers | Aggregates module with Wilson CI on distinct cases and `evidence: ok/insufficient`. | P3b-2, P3b-4, this PR |
| G4 | **Two definitions of the same metric.** `scoring.ModelScores.metrics()` averages per fixture (macro); `cases.summarize` pools cases (micro). They agree today only because heal runs on one fixture. | `scoring.py`, `cases.py` | v2 defines micro (pooled) as the headline rate and per-fixture rates for the worst-fixture tail. | design v2 §9 |
| G5 | **A heal case whose reference spec already passes on the variant is scored.** If a planted bug fails to break the test at run time (served differently, cached), a "passed" ends up a false heal the healer never caused. | `runner.py:_heal` stores `initial_status` but nothing reads it | Proposed: `initial_status == "passed"` ⇒ case is a fixture fault, excluded and listed. | *new* P3-13 |

### High: blocks the M2 ranking

| # | Gap | Fix | ID |
| --- | --- | --- | --- |
| G6 | No `--repeat k`; `done_keys` and `latest_rows` ignore `trial`, so repeated rows would overwrite each other | `latest_rows` now keys on trial (this PR); runner loop and resume still to do | P3b-1 |
| G7 | No p50/p95 latency, tokens or cost per success computed from runs | Call-level usage aggregates (this PR) | P3b-2 |
| G8 | The generate call's own usage and errors sit on the `generate/specs` header row, which `cases_from_rows` skips. A crashed generate call disappears from every integration. | Call-level aggregates read raw rows, so the error and latency are counted (this PR). Emitting an error `EvalCase` for it changes a score, so it needs a decision. | *new* P3-14 |
| G9 | Fixtures have 3 + 3 heal cases; the bar is 30 + 30 | Taxonomy, then grow shop-lite and add two apps | P2-4, P2-5, P2-6, P2-9 |
| G10 | `models_meta` is always empty (quant, context, digest) | Read Ollama `/api/show` | P3-5 |
| G11 | One model in every slot; no per-tier policies | Policy spec in `--models` | P3-6 |
| G12 | No stage time budgets or "qualifies" verdict | `time_budget_s` in target.yaml, verdict in aggregates | P3b-9, P3b-10 |

### Medium: correctness and provenance

| # | Gap | Fix | ID |
| --- | --- | --- | --- |
| G13 | Rows carry no `run_id`; provenance lives only in the manifest. Once rows leave `results/<run_id>/` (DeepEval, Promptfoo), the CLAUDE.md rule "every stored result carries model, prompt version, target version, dataset hash, seed, machine, timestamp" is not met on the row. | Add `run_id` to rows (schema v1.1, additive) and copy provenance into integration metadata | *new* P1-6 |
| G14 | `valid_spec_rate` counts `error` rows as valid | Count only `passed`/`failed` as valid; logged decision | *new*, with P3-14 |
| G15 | `KNOWN_ASSERTIONS` lacks `title_contains`, which Argus supports | Add with a decision row | P2-8 |
| G16 | Discovery never gets past login on shop-lite | Start path and credentials in the answer key | P2-7 |
| G17 | Answer keys have no bug kind (taxonomy) or seed fields | Add `bug_kind` to `Variant` after P2-4; seed fields with Phase 2b | P2-4, P2b-2 |
| G23 | Resume doesn't retry an `error` row for a generated spec when the generate header succeeded (found in PR review) | Re-execute stored specs whose latest row is `error` | P3-14 |
| G24 | Usage from a failed paid call reaches `spent_usd` but not its `error` row, so cost per success understates paid errors | `BridgeError` carries usage; runner writes it on the error row | *new*, with P3-14 |
| G25 | After a budget stop, resume can mark the run `complete` once the generate header exists, even if spec rows are missing; Promptfoo grades a partial heal cell without saying cases are missing | Runner checks expected rows before `complete`; provider carries the stop status | *new*, with P3-14 |
| G26 | Budget scope is one results directory. The Promptfoo provider stores every cell for a model under `results/promptfoo/<model>`, so later cells and later evaluations sharing that directory inherit its `spent_usd` | Bind the spend ledger to an evaluation id; until then use a fresh `results:` directory per evaluation. Local models cost 0, so only the cloud reference run is affected | *new*, with P3-14 |
| G18 | `min_cases` and `time_budget_s` are not in the target schema | Add fields with defaults | P3b-4, P3b-9 |

### Low: process

| # | Gap | ID |
| --- | --- | --- |
| G19 | Design docs never had the fresh-context review | P1-3 |
| G20 | Promptfoo granularity still open | P1-4 |
| G21 | Mac runner not registered; Argus fixes not upstream (both need you) | P0-5, P3-4 |
| G22 | `LICENSES.md` missing | P0-7 |

## What this PR closes

- G1, G2, G3, G7 in a new pure module `forge.aggregate` (no existing score changes).
- G4 resolved on paper in eval-harness v2 §9.
- G6 partly: `latest_rows` keys on `trial`; `EvalCase.trial` added.
- G8 partly: call-level error rate and latency include the generate header row.
- P3-10: `cases.summarize` adds `error_rate`.

## What I recommend next, in order

1. **P1-3** fresh-context review of eval-harness v2 (it now has every formula in one place).
2. Accept or change the three *proposed* decisions (errors out of denominators, macro vs micro, `initial_status` exclusion), then switch `forge.cases` and the integrations to `forge.aggregate` (P3b-3).
3. **P3b-1** `--repeat k` in the runner.
4. **P2-4 → P2-5** to reach 12 + 12 on shop-lite.
5. **G13** `run_id` on rows.
