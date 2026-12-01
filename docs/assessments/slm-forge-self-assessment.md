# SLM Forge: honest self-assessment

Date: 2026-11-30. State assessed: the `feat/framework-plugins` branch (stacked on PRs #1 to #4) plus the first live run (PR #3). Re-score after each phase and keep the old tables below, so the trend is visible.

## Overall: 4.6 / 10. A promising prototype, not yet a credible benchmark.

The direction and metric design are sound, and the tool has already earned its keep by finding two real Argus bugs. But the evidence base is far too thin to rank models: 1 run, 2 models, 12 heal cases, no repeats and no confidence intervals. Today a sceptical QA lead should believe our **bug findings** but not yet our **model rankings**.

| Dimension | Score | Why | Fix (roadmap phase) |
| --- | --- | --- | --- |
| Direction clarity | 8 | "Test the AI inside the product, scored by product outcomes" is clear and different from generic eval tools | Keep it on the README's first line |
| Metric validity | 8 | Outcome-based, no LLM judge; the false-heal rate maps to mutation testing and to the costliest real failure | Add escalation rate and cost per success for router policies (3b) |
| Statistical power | 2 | 12 heal cases, one trial each. 0 false heals in 12 cases still allows a true rate above 20% (Wilson 95%) | ≥30 bug + 30 cosmetic cases, `--repeat 5`, CIs on every rate (3b) |
| Tail and reliability | 2 | `forge.stats` exists, but no run has repeats yet, so pass^k and p95 can't be computed | `--repeat k` and a trial index (3b) |
| Contamination resistance | 3 | Fixtures are hand-written and will be public once open-sourced | Seeded fixture surface and held-out seeds (2b) |
| Model coverage | 3 | Only 2 models, picked from what fit, not by criteria | Candidate set v1 with written criteria, 4 per run, anchors kept (3b) |
| Fixture breadth | 3 | One demo app with variants, plus TodoMVC for discover and generate only | A second, form-heavy app; more break kinds (2, 3b) |
| Reproducibility | 7 | Every row has model, fixture hash, Argus pin, seed and machine; runs resume | Record quant and context length; fixed temperature (3b) |
| Framework integration | 6 | DeepEval metrics and the Promptfoo provider work in unit tests, with parity against old scores | One real Promptfoo and DeepEval run on the Mac Mini (4) |
| Real-world evidence | 5 | One live run found two real Argus bugs, now fixed (pending upstream push) | Re-run on patched Argus; show before/after (3) |
| Generality | 4 | The core is generic and tested for it, but only one agent has been tried | A second agent target before claiming "for any agent" (Later) |

**Weighting:** the overall is the mean of the 11 scores (4.6), rounded to one decimal. We don't weight, because any weighting would be ours to tune.

## The three biggest risks, in order
1. **Ranking from noise.** With today's case counts, a single lucky run could flip which model "wins". Until Phase 3b lands, report findings and failure examples, not rankings.
2. **Measuring Argus, not the model.** Two of three blockers in the first run were Argus bugs. Each model comparison must run on a pinned Argus version with known bugs fixed, and errors must stay separate from failures.
3. **Planted bugs that are too easy or too few.** Three bug variants can't represent real regressions. More kinds are needed (data, state, timing, permissions), as mutation testing uses many operator types.

## What would move the score most per hour
| Change | Est. | Expected lift |
| --- | --- | --- |
| `--repeat 5` + CIs + pass^k in output | 2 h | Statistical power 2→5, tail 2→6 |
| Scale variants to 30+30 cases on shop-lite | 3 h | Statistical power →6 |
| Candidate set v1 run (4 models) | 1 h of setup + Mac Mini time | Model coverage 3→6 |
| Seeded fixture surface | 4 h | Contamination 3→6 |

Doing these four (about 10 hours) should take SLM Forge to roughly 6.5/10: credible enough to publish rankings with stated uncertainty.

## History
| Date | Overall | Note |
| --- | --- | --- |
| 2026-11-30 | 4.6 | First self-assessment, after the first live run and the plug-in refactor |
| 2026-12-01 | 4.6 (unchanged) | Correction: the "12 heal cases" were pooled over 2 models. Per model there were 3 bug and 3 cosmetic cases, so 0 false heals in 3 bug cases allows a true rate up to 56% (Wilson 95%). Statistical power stays at 2. |
