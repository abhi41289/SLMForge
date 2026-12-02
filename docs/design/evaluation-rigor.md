# Evaluation rigor: model choice, credible metrics, tail scoring

Status: accepted 2026-11-30. Companion to [framework-integrations.md](framework-integrations.md).

An eval harness is only worth what its numbers can be trusted for. This note covers three things: how we pick models so we don't test a strawman, why each metric is the right one and how we stop it from lying, and how we score the tail instead of the average.

---

## 1. Picking models without the usual pitfalls

### Pitfalls we avoid
| Pitfall | What goes wrong | What we do instead |
| --- | --- | --- |
| Ad-hoc picks ("whatever was pulled") | You conclude "small models can't do this" from two weak models | A written, dated candidate set chosen by fixed criteria, refreshed each quarter |
| Testing only the newest models | No baseline, so you can't tell whether a gain is real | Keep last quarter's best as an anchor in every run |
| Leaderboard scores as the answer | General benchmarks don't predict a specific agent step | Leaderboards only shortlist; our outcome metrics decide |
| One model for every slot | Hides that a 1.7B model might be fine for discovery while generate needs 4B | Score per stage, then pick a model per Argus tier (fast, default, premium) |
| Ignoring quantization and context | A model "fits" at Q4 with 2k context but not with the 8k a page dump needs | Record quant and context length in every row; test at the context Argus actually sends |
| Comparing at different temperatures | Differences come from sampling, not the model | Same temperature and seed per run; repeat runs (section 3) |

### Selection criteria (8 GB Mac Mini, Argus running beside it)
1. Fits in about 3.5 GB of weights at Q4, leaving room for Argus's Docker VM.
2. Available on Ollama with an open licence that allows our use.
3. Trained for instruction following and structured (JSON or tool) output, because every Argus step expects JSON.
4. A shortlist signal from public benchmarks that resemble the step: function calling (BFCL) and instruction following (IFEval) for generate and heal, plus a coding benchmark for writing selectors. These benchmarks shortlist models; they never rank them.

### Candidate set v1 (verify each tag with `ollama pull` on the Mac Mini)
| Model | Size | Why it is in |
| --- | --- | --- |
| `qwen2.5:3b` | 3B | Anchor from the first live run |
| `llama3.2:3b` | 3B | Anchor; the only one to pass Discover so far |
| `qwen3:4b` | 4B | Newer Qwen generation; strong structured output for its size |
| `gemma3:4b` | 4B | Different model family, which guards against one family's quirks |
| `phi4-mini` | 3.8B | Reasoning-heavy small model, worth testing on heal |
| `qwen2.5-coder:3b` | 3B | Code-tuned, which may write better selectors and specs |
| `qwen3:1.7b` | 1.7B | Floor: is discovery possible with an even smaller model? |

At most 4 models run per experiment, to keep runs short. The rest rotate in.

### Routers and cascades (out-of-the-box option)
The real question for Argus may not be "which one model" but "which **policy**":
- **Per-tier assignment.** Argus already has three LiteLLM tiers, so we can score combinations such as a 1.7B model for discovery and a 4B model for heal.
- **Cascade (RouteLLM-style).** Try the small model first and escalate to a bigger or cloud model only when its output fails a cheap check: invalid JSON, an unknown assertion, or a spec that won't run. LiteLLM's router fallbacks can do this without changing Argus.
- **What we score for a policy:** outcome metrics as usual, plus the **escalation rate** and the **cost per successful outcome**. A cascade that escalates 10% of the time at near-zero cost can beat any single model.

### How results scale
Each run records the model, quant, context and machine. When a 16 GB+ machine is available, the same fixtures and metrics run on 7B to 14B models with nothing else changed, and the small-model results remain the baseline. We don't plan bigger models now (decision: small models only), but nothing blocks them.

---

## 2. Credibility: what we score and why it can be trusted

### The core idea: score outcomes, not text
We score what happened in the product, as SWE-bench does (its patches must make real tests pass) and as mutation testing does (planted mutants must be killed by the suite):

| Metric | What it measures | Why it's the right measure |
| --- | --- | --- |
| `bug_catch` / **false-heal rate** | After healing, does a planted real bug still fail? | This is mutation testing applied to a self-healing engine: each planted bug is a mutant, and a heal that makes it pass lets the mutant survive. Hiding a real bug is the costliest failure a test engine can have. |
| `heal_success` | Is a cosmetic break (renamed id, moved button) healed? | This is the feature's whole value. It is measured by the healed test passing on the changed app, not by how the fix reads. |
| `spec_executability` | Is a generated test well-formed, and does it pass on the healthy app? | A test that doesn't run or always fails is worthless, whatever it says. |
| `discovery_coverage` | Did discovery find the known flows (all critical ones)? | Generate can only test what discovery found. |

### Threats to validity and how we handle them
| Threat | Risk | Control |
| --- | --- | --- |
| **LLM-judge bias** | A judge rewards fluent nonsense or shares the tested model's blind spots | No judge for any Argus metric; every score comes from a browser run against a known answer |
| **Contamination** | Public fixtures end up in training data, so models "remember" answers | Fixtures are generated per run: ids, labels, prices and copy are randomized from a seed, while each planted break keeps its meaning. The seed is recorded. A held-out set of seeds is never published. |
| **Too few cases** | 12 heal cases and one run say almost nothing | Report a 95% Wilson interval on every rate. Target at least 30 bug cases and 30 cosmetic cases per model before claiming a ranking. |
| **Run-to-run noise** | One lucky run decides the ranking | Repeat each case k times (k = 5 by default) and report pass^k (section 3) |
| **Cherry-picked fixtures** | Fixtures are written to suit one model | Thresholds and fixtures are frozen before a run (pre-registered in `target.yaml` and the answer key), and every change is logged in `decisions.md` |
| **Harness bugs scored as model failures** | Argus crashed, and the model took the blame | Errors are reported separately from failures. The first live run showed that two of three "model failures" were Argus bugs. |
| **Overfitting to our own apps** | Good scores only on shop-lite | At least one public app (TodoMVC), and more fixture kinds over time (forms, tables, auth) |

### What we deliberately don't claim
- General model quality: we measure fitness for one agent step on one kind of app.
- Real-world bug rates: planted bugs are a proxy, like mutants in mutation testing.
- Anything from fewer cases than the threshold above. Below it, the report says "insufficient evidence".

---

## 3. Tail thinking: score the p95, not the mean

A test engine runs in CI every day. A model that false-heals 1 run in 20 will hide a real bug about once a month in a daily pipeline. Averages hide exactly that. So for every model and stage we report:

| Tail measure | Definition | Why |
| --- | --- | --- |
| **pass^k** | Share of cases that succeed in **all** k repeated runs (as in tau-bench) | Reliability, not luck. pass@1 = 80% can be pass^5 = 30%. |
| **Any-false-heal over k** | Did a bug case ever end passing in any of the k runs? | One false heal anywhere is a fail for the headline metric |
| **Worst-fixture score** | The minimum of each metric across fixtures | A model is only as good as its worst app |
| **p95 latency per step** | 95th percentile of the seconds per bridge call | CI timeouts are set by the tail, not the mean |
| **p95 tokens and cost per successful outcome** | Tail cost, counting retries and escalations | Budget surprises come from the tail |
| **Error rate** | Share of crashes and timeouts, kept apart from failures | Unstable models break pipelines even when they are "right" on average |

**Pass bar (proposed):** a model qualifies for a stage only if its pass^5 meets the stage's threshold, its worst-fixture score is no more than 0.15 below the mean, it has zero false heals across all k runs, and its p95 latency is within the stage's time budget.

---

## 4. How this lands in the code
- `forge.stats`: Wilson intervals, pass^k, p95. Unit tested.
- The collector has `--repeat k` (P3b-1); each row carries a `trial` index and the manifest records `repeat`.
- Fixture randomization from a seed (roadmap Phase 2b).
- Integrations report the tail measures: DeepEval through each case's score and trial, Promptfoo through `--repeat` and our assertions.
