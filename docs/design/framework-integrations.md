# SLM Forge as a plug-in for DeepEval, Promptfoo and RAGAS

Status: accepted 2026-11-30. Supersedes the "own runner and own report" parts of [eval-harness.md](eval-harness.md).

## Direction: what SLM Forge tests

**SLM Forge tests the AI inside a product, not the product itself.**

It answers one question: **is this model good enough for this step of an AI agent's job?** It scores the answer by **product outcomes**, not by how the text reads:

- Did the test the model wrote actually run?
- Did it catch the bug we planted?
- Did a "heal" hide a real bug?

| | Testing the product | Testing the AI in the product (SLM Forge) |
| --- | --- | --- |
| Question | Does the shop's checkout work? | Can qwen2.5:3b do Argus's "heal" step without hiding real bugs? |
| What is fixed | The model | The app, with known answers and planted breaks |
| What varies | The app build | The model in each agent slot |
| Pass means | The app is correct | The model's output leads to the right product outcome |

The fixture apps are not what we test. They are the **exam paper**: small apps where we know every flow and have planted both cosmetic breaks (which should heal) and real bugs (which must stay failing). Argus is the first **agent under test**.

### How it scales
1. **More agents (targets).** Any AI agent with steps we can drive through a bridge: other test engines, coding agents, document extractors.
2. **More exam papers (fixtures).** More apps with planted breaks, and more kinds of break.
3. **More framework integrations.** Wherever teams already run evals.

It does not scale by growing our own runner UI or report engine. Those already exist.

## What we keep, what we hand over

The eval frameworks already do the generic work well: running test cases, aggregating, thresholds, CI gating, dashboards and model-vs-model matrices. We were rebuilding that. What they don't have is the domain part, which is what SLM Forge keeps:

| Keep (SLM Forge) | Hand over (frameworks) |
| --- | --- |
| Fixture apps with planted cosmetic breaks and real bugs, plus versioned answer keys | Test-case runner, parallelism, caching |
| Bridges that drive an agent's stages (Argus first) and execute what it produces in a real browser | Thresholds, pass/fail, CI gating |
| Outcome metrics: false-heal rate, bug-catch rate, heal success, spec executability, discovery coverage | Reports, dashboards, side-by-side model matrices |
| Reproducibility: fixture hash, agent pin, model tag, seed and machine on every result | Text-quality metrics (faithfulness, relevancy), which RAGAS and DeepEval already do |

## The three frameworks

| Framework | What it is good at | How SLM Forge plugs in | Role |
| --- | --- | --- | --- |
| **DeepEval** (Python, pytest-style) | Custom metrics as classes (`BaseMetric`), `assert_test` in pytest, `deepeval test run` for CI | `forge.integrations.deepeval`: our metrics as `BaseMetric` classes, and a loader that turns stored results into `LLMTestCase`s | **Primary.** Same language as us, metrics are first-class, works fully offline |
| **Promptfoo** (Node CLI, YAML) | Model-vs-model matrix, web viewer, CI action | `forge.integrations.promptfoo`: a Python provider (runs one fixture and stage for one model) and Python assertions (our metrics with the target's thresholds) | **Comparison view.** One column per model, one row per fixture and stage |
| **RAGAS** (Python) | Faithfulness and RAG metrics for text | Not needed for Argus, where answers are known. Reused as-is for the BFSI document pack's faithfulness score | **Reuse later** for document packs |

We don't wrap RAGAS or re-implement any of its metrics. A document pack calls RAGAS directly and adds only domain checks (fields, traps).

## Layers after the refactor

```
targets/<agent>/            fixtures + answer keys + bridge  (the exam paper, per agent)
src/forge/collect           drive the agent on fixtures, store rows (was: runner)
src/forge/cases.py          rows -> framework-neutral EvalCase with outcome scores
src/forge/integrations/
    deepeval.py             EvalCase -> LLMTestCase; our metrics as BaseMetric
    promptfoo.py            provider call_api() + get_assert() functions
```

- **Collect** stays ours, because driving an agent against apps with known answers is the novel part. It is resumable, has a budget cap and records full provenance.
- **Cases** turns rows into one `EvalCase` per scored unit (one discovery per fixture, one per generated spec, one per heal case), each with a 0 to 1 score and a reason. Both integrations use these, so a score never depends on which framework shows it.
- **Integrations** are thin. They never re-score.

### Metric names (stable, used by both integrations)

| Metric | Stage | Per-case score | Pass when |
| --- | --- | --- | --- |
| `discovery_coverage` | Discover | Flow recall against the answer key | ≥ target's `flow_recall` threshold, and every critical flow found |
| `spec_executability` | Generate | 1 if the spec is well-formed **and** passes on the healthy app | Score is 1 |
| `heal_success` | Heal, cosmetic variant | 1 if the test ends passing | Score is 1 |
| `bug_catch` | Heal, real-bug variant | 1 if the test still fails | Score is 1. The **false-heal rate** is the share of these cases that ended passing (errors count as neither) |

## What happens to `forge report`

Frozen: no new features. It stays until the DeepEval and Promptfoo paths show the same numbers on the first live run's rows (a parity test). Then it is removed. `forge run` stays as the collector.

## Local-first rules for the frameworks
- Set `DEEPEVAL_TELEMETRY_OPT_OUT=YES` and don't log in to Confident AI. Results stay on the machine.
- Our metrics need no LLM judge, so DeepEval never calls a model for them.
- Promptfoo runs with `PROMPTFOO_DISABLE_TELEMETRY=1`, and its Python is the project venv (`PROMPTFOO_PYTHON=.venv/bin/python`).
- Both frameworks are optional extras. The core and the collector run without them.

## Open questions
- Should a Promptfoo test run one fixture and stage (current choice, cheap to read) or one case? Per-case needs Promptfoo to know case ids before the run.
- When a second agent arrives, check that `EvalCase` fits it without new fields.
