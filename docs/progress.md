# Progress tracker

Updated: 2026-11-30. Newest first. Update this file in every PR that changes the status of the work. The phase plan is in [roadmap.md](roadmap.md), the reasoning is in [learnings.md](learnings.md), and the latest honest score is in [assessments/slm-forge-self-assessment.md](assessments/slm-forge-self-assessment.md).

## Current state
- **Self-assessment:** 4.6 / 10. Direction and metrics are strong. Evidence is too thin to rank models yet.
- **Direction:** test the AI inside the product, scored by product outcomes. SLM Forge is a plug-in for DeepEval and Promptfoo (RAGAS reused for documents).
- **Models:** small only (≤4B, 8 GB Mac Mini). Candidate set v1 is written down; tags not yet verified.
- **Next up:** `--repeat k` and pass^k, scaling to 30+30 heal cases, then a candidate-set run on the patched Argus.

## Done
| Date | What | Where |
| --- | --- | --- |
| 30 Nov | README rewritten for public: CI job table, requirements, scope/limits, docs index | This PR |
| 30 Nov | Hosted CI upgraded: lint+format, mypy, unit+coverage on 3.11/3.12, `forge target validate`, Playwright fixture selftest; ollama smoke stays Mac-only | This PR |
| 30 Nov | Missing `docs/assessments/qvac.md` added | PR #7 |
| 30 Nov | PRs #1 to #5 merged; stacked work (QVAC, learnings, plug-ins) brought into `main` | PR #6 |
| 30 Nov | Plug-in refactor: `forge.cases`, DeepEval metrics, Promptfoo provider and assertions, parity test | This PR |
| 30 Nov | Evaluation rigor plan (model selection, credibility, p95/pass^k) and `forge.stats` | This PR, [evaluation-rigor.md](design/evaluation-rigor.md) |
| 30 Nov | Honest self-assessment, 4.6/10, with fixes | This PR |
| 30 Nov | Learnings log; small-models-only switch | PR #4 |
| 30 Nov | Argus fixes written: `url_matches`, healer crash on bad model values (208 Argus tests pass) | Patches in project files; upstream PR needs push access |
| 30 Nov | First live run on the Mac Mini (qwen2.5:3b, llama3.2:3b), $0 | PR #3 |
| 30 Nov | Tether QVAC SDK assessment; QVAC as an optional runtime | PR #2 |
| 30 Nov | Argus harness: fixtures, bridge, collector, metrics, report | PR #1 |
| 30 Nov | Scaffold, plan, roadmap, CI | `main` |

## In progress
| What | Blocked on |
| --- | --- |
| Argus upstream PR | Push access to Skopaq-AI/skopaq for this session, or apply the patches by hand |

## Next (in order)
1. `forge run --repeat k` with a trial index; pass^k, Wilson CIs and p95 latency in both integrations (Phase 3b).
2. Scale shop-lite to at least 30 bug and 30 cosmetic heal cases (Phase 3b).
3. Verify candidate set v1 tags on the Mac Mini; run 4 models on the patched Argus (Phase 3b).
4. Real Promptfoo and DeepEval runs on the Mac Mini, then remove `forge report` (Phase 4).
5. Seeded fixture surface and held-out seeds (Phase 2b).
6. Re-score the self-assessment.

## Score history
| Date | Self-assessment | Models tested | Heal cases per model | Repeats |
| --- | --- | --- | --- | --- |
| 30 Nov | 4.6 | 2 | 12 | 1 |
