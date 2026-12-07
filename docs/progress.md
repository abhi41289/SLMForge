# Progress tracker

Updated: 2026-12-07. Update this file in every PR that changes the status of a task. Task IDs, details and acceptance criteria are in [roadmap.md](roadmap.md); reasoning is in [learnings.md](learnings.md); the latest honest score is in [assessments/slm-forge-self-assessment.md](assessments/slm-forge-self-assessment.md).

Status values: `done`, `in progress`, `blocked` (on what), `todo`. **[you]** = needs Abhishek. **[Mac]** = needs the Mac Mini with Ollama.

## Current state (7 Dec 2026)
- **Self-assessment:** 4.6 / 10. Direction and metrics are strong; evidence is too thin to rank models. Target ≥6.5 at M2. `forge recommend` now says "insufficient evidence" instead of implying a rank.
- **Milestone:** M0 done. Working towards **M1** (trustworthy unattended run on the patched Argus pin). The recommendation code for **M2** is in place; the Mac run is not.
- **Code:** collector (`forge run --repeat`), fixture server and self-test, outcome metrics, `forge.cases`, DeepEval and Promptfoo integrations (CIs, pass^k, insufficient-evidence label, generation-call p95), `forge.stats`, `forge.aggregate`, `forge recommend`, result schema v1 (`forge.schema`). Coverage gate 80%. A finished case floor is not reset by one partial extra case. A finished empty generation disqualifies generate. Resume refuses a different pin, seed, or fixture, and finishes specs stored on the generation header.
- **CI:** hosted lane green (lint, types, unit 3.11/3.12, target validate, fixture self-test). Mac lane not registered yet.
- **Evidence so far:** 1 live run, 2 models (qwen2.5:3b, llama3.2:3b), 12 heal cases, 1 trial. Found 2 Argus bugs; 0 false heals (only because nothing healed).
- **PRs:** #1 to #8 all merged; this branch is P1-2.
- **AI PR review:** Claude Code Action workflow added (`.github/workflows/claude-review.yml`). Without `ANTHROPIC_API_KEY` the job skips and stays green; with the key it reviews Cursor bot PRs (`allowed_bots: cursor`). See [ai-review.md](ai-review.md).

## Needs you (blocking the critical path)
| ID | What | Unblocks |
| --- | --- | --- |
| P3-4 | Apply `argus-fixes/0001` and `0002` to Skopaq-AI/skopaq and merge, or connect a GitHub account with push access there | P3-7 re-pin, P3-8 patched re-run, M1 |
| P0-5 | Register the Mac Mini as a self-hosted runner (`self-hosted, macOS, ollama`), set `MAC_RUNNER=on` | Mac CI lane, P4-6 eval workflow |
| P0-6 | Ask TCS in writing about the open-source side project | Phase 7 only |
| P0-4 | Branch protection on `main` | Safer agent work |

## Milestones
| ID | Milestone | Target | Status |
| --- | --- | --- | --- |
| M0 | Foundation | 30 Nov | done |
| M1 | Trustworthy unattended run on patched Argus | 13 Dec | in progress (blocked on P3-4) |
| M2 | Credible ranking (4 models × k=5 × 30 + 30 cases, CIs, tails) | 3 Jan | todo |
| M3 | First report in DeepEval and Promptfoo; `forge report` removed | 10 Jan | todo |
| M4 | Go / change / stop after 5 conversations | 17 Jan | todo |
| M5 | Public release | after M4 | todo |
| M6 | BFSI pack (optional) | after M4 | todo |

## Task board

### Phase 0: Set up
| ID | Task | Status | Where |
| --- | --- | --- | --- |
| P0-1 | Repo, scaffold, CLAUDE.md, Cursor rules | done | `main` |
| P0-2 | Hosted CI (lint, mypy, unit + coverage 3.11/3.12, validate, self-test) | done | PR #8 |
| P0-3 | Argus pinned (`03427e2`) | done | `targets/argus/target.yaml` |
| P0-4 | **[you]** Branch protection | todo | |
| P0-5 | **[you] [Mac]** Self-hosted runner | todo | |
| P0-6 | **[you]** TCS contract check | todo | |
| P0-7 | `LICENSES.md` | todo | |

### Phase 1: Design
| ID | Task | Status | Where |
| --- | --- | --- | --- |
| P1-1 | Design docs (harness, integrations, rigor, runners) | done | `docs/design/` |
| P1-2 | Result row and manifest schema v1 | done | this PR |
| P1-3 | Fresh-context review | todo | |
| P1-4 | Promptfoo granularity decision | todo | |
| P1-5 | **[you]** Book 3 validation conversations | todo | |

### Phase 2: Fixtures
| ID | Task | Status | Where |
| --- | --- | --- | --- |
| P2-1 | shop-lite, 3 + 3 variants, self-test | done | PR #1 |
| P2-2 | TodoMVC answer key | done | PR #1 |
| P2-3 | Answer keys versioned and hashed | done | PR #1 |
| P2-4 | Planted-bug taxonomy | todo | |
| P2-5 | shop-lite to 12 + 12 | todo | |
| P2-6 | loan-form app, 12 + 12 | todo | |
| P2-7 | Discovery behind login | todo | |
| P2-8 | `title_contains` assertion | todo | |
| P2-9 | admin-table app, 6 + 6 | todo | |

### Phase 2b: Seeded fixtures
| ID | Task | Status |
| --- | --- | --- |
| P2b-1 | Design note | todo |
| P2b-2 | Renderer, `forge fixture render --seed` | todo |
| P2b-3 | Self-test over 10 seeds in CI | todo |
| P2b-4 | **[you]** Held-out seeds | todo |

### Phase 3: Harness core and patched Argus
| ID | Task | Status | Where |
| --- | --- | --- | --- |
| P3-1 | Store, metrics, bridge, fixture server, `forge run` | done | PR #1 |
| P3-2 | First live run, 2 × 3B, $0 | done | PR #3, [results](results/2026-11-30-first-live-run.md) |
| P3-3 | Argus fixes written (208 Argus tests pass) | done | project files `argus-fixes/` |
| P3-4 | **[you]** Land Argus fixes upstream | blocked: no push access to Skopaq-AI/skopaq from this session | |
| P3-5 | Quant, context, temperature, digest per model | todo | |
| P3-6 | Per-tier model assignment | todo | |
| P3-7 | Re-pin Argus to the fixed commit | todo (needs P3-4) | |
| P3-8 | **[Mac]** Re-run anchors on patched pin | todo (needs P3-7, P0-5 or manual run) | |
| P3-9 | **[Mac]** Determinism check | todo | |
| P3-10 | `error_rate` metric | done | `summarize`, both integrations |
| P3-11 | Argus healer-guard proposal text | todo | |
| P3-12 | **[Mac]** One cloud reference run | todo | |

### Phase 3b: Evaluation rigor
| ID | Task | Status | Where |
| --- | --- | --- | --- |
| P3b-0 | `forge.stats` | done | PR #5 |
| P3b-1 | `--repeat k` with trial index | done | `forge run --repeat` |
| P3b-2 | Aggregates module | done | `forge.aggregate` |
| P3b-3 | Aggregates in DeepEval and Promptfoo | done | reason + `namedScores`; `reliability_report` |
| P3b-4 | Minimum evidence rule | done | `target.yaml` `min_cases` |
| P3b-5 | Case-count check | blocked | Checker prints the live count. The `ok` line waits on P2-5, P2-6 and P2-9 (now 3 + 3) |
| P3b-6 | **[Mac]** Verify candidate set v1 | todo | |
| P3b-7 | **[Mac]** Candidate-set run | todo | |
| P3b-8 | Router and cascade policies | todo | |
| P3b-9 | Stage time budgets | done | `time_budget_s` in `target.yaml` |
| P3b-10 | "Qualifies" verdict | done | `forge recommend` |

### Phase 4: First report
| ID | Task | Status | Where |
| --- | --- | --- | --- |
| P4-1 | Cases, DeepEval metrics, Promptfoo provider, parity test | done | PR #5 |
| P4-2 | Parity on real rows | todo | |
| P4-3 | **[Mac]** Real Promptfoo run | todo | |
| P4-4 | **[Mac]** Real DeepEval run | todo | |
| P4-5 | Remove `forge report` | todo | |
| P4-6 | Mac eval workflow | todo | |
| P4-7 | Findings write-up | todo | |

### Phase 5 to 8
| Phase | Status |
| --- | --- |
| 5. Validate and decide (P5-1..4) | todo |
| 6. BFSI pack (P6-1..6), optional | todo |
| 6b. QVAC runtime (P6b-1..5), optional | assessed only ([report](assessments/qvac.md)) |
| 7. Open source (P7-1..8) | todo |
| 8. Heavier models on external compute (P8-1..5), optional | todo; needs a decision first |

## Next up for an agent (no blockers)
In this order; each is one PR:
1. **P2-4** bug taxonomy, then **P2-5** shop-lite to 12 + 12.
2. **P2-6** loan-form app, **P2-9** admin-table app.
3. **P3-5** model metadata, **P3-6** per-tier assignment, **P0-7** `LICENSES.md`, **P2-8** `title_contains`, **P4-2** parity on real rows.
4. **P3-11** Argus healer-guard proposal text.

## Deploying a recommendation (needs you, then the Mac)
The verdict code is ready. A model can be recommended only after this sequence:
1. **[you] P3-4** Land `argus-fixes/0001` and `0002` on Skopaq-AI/skopaq, then **P3-7** re-pin.
2. **[you] [Mac] P0-5** Register the self-hosted runner and set `MAC_RUNNER=on`.
3. **[Mac] P3-8** `uv run forge run targets/argus --models ollama/qwen2.5:3b,ollama/llama3.2:3b --repeat 5 --seed 0`
4. **[Mac]** `uv run forge recommend targets/argus`
5. Grow fixtures to 30 cosmetic + 30 bug cases (P2-5, P2-6, P2-9). Until then the command is supposed to say insufficient evidence.
6. After those fixtures exist, run the same `forge run --repeat 5` again, then `forge recommend`. Treat a `qualifies` line as a ranking only from that second run.

## Done log
| Date | What | Where |
| --- | --- | --- |
| 7 Dec | P3b-1 `--repeat`, P3-10 `error_rate`, P3b-2 aggregates, P3b-3 integration tails, P3b-4 minimum evidence, P3b-5 case-count warning, P3b-9 time budgets, P3b-10 `forge recommend` | this PR |
| 1 Dec | P1-2 result/manifest schema v1 (`forge.schema`); store validates on write; v0 rows still load | this PR |
| 1 Dec | Roadmap rewritten with task IDs, acceptance criteria, metric rationale, dependency graph, risks and an optional heavier-models phase; progress tracker restructured | prior PR |
| 30 Nov | README rewritten for public: CI job table, requirements, scope and limits | PR #8 |
| 30 Nov | Hosted CI upgraded: lint + format, mypy, unit + coverage on 3.11/3.12, target validate, Playwright fixture self-test | PR #8 |
| 30 Nov | Missing `docs/assessments/qvac.md` added | PR #7 |
| 30 Nov | Stacked PRs #2, #4, #5 brought into `main` | PR #6 |
| 30 Nov | Plug-in refactor: `forge.cases`, DeepEval metrics, Promptfoo provider and assertions, parity test | PR #5 |
| 30 Nov | Evaluation rigor plan and `forge.stats`; self-assessment 4.6/10 | PR #5 |
| 30 Nov | Learnings log; small-models-only switch | PR #4 |
| 30 Nov | Argus fixes written: `url_matches`, healer crash on bad model values | project files |
| 30 Nov | First live run on the Mac Mini (qwen2.5:3b, llama3.2:3b), $0 | PR #3 |
| 30 Nov | Tether QVAC SDK assessment; QVAC as an optional runtime | PR #2 |
| 30 Nov | Argus harness: fixtures, bridge, collector, metrics, report | PR #1 |

## Score history
| Date | Self-assessment | Models tested | Distinct heal cases per model | Repeats |
| --- | --- | --- | --- | --- |
| 30 Nov | 4.6 | 2 | 6 (3 cosmetic + 3 bug) on shop-lite; 12 rows over 2 models | 1 |
