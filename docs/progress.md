# Progress tracker

Updated: 2026-12-09. Update this file in every PR that changes the status of a task. Task IDs, details and acceptance criteria are in [roadmap.md](roadmap.md); reasoning is in [learnings.md](learnings.md); the latest honest score is in [assessments/slm-forge-self-assessment.md](assessments/slm-forge-self-assessment.md).

Status values: `done`, `in progress`, `blocked` (on what), `todo`. **[you]** = needs Abhishek. **[Mac]** = needs the Mac Mini with Ollama. **[agent]** = Cursor / Claude Code can do unblocked.

## Current state (7 Dec 2026)
- **Self-assessment:** 4.6 / 10. Direction and metrics are strong; evidence is too thin to rank models. Target ≥6.5 at M2.
- **Milestone:** M0 done. Working towards **M1** (trustworthy unattended run on the patched Argus pin). **Blocked on you:** P3-4 (Argus upstream) and ideally P0-5 (Mac runner).
- **Code:** collector (`forge run`), fixture server and self-test, outcome metrics, `forge.cases`, DeepEval and Promptfoo integrations, `forge.stats`, result schema v1 (`forge.schema`). Coverage gate 80%. AI PR review workflow present (needs Anthropic secret).
- **CI:** hosted lane green (lint, types, unit 3.11/3.12, target validate, fixture self-test). Mac lane not registered yet.
- **Evidence so far:** 1 live run, 2 models (qwen2.5:3b, llama3.2:3b), 6 heal cases per model (3 cosmetic + 3 bug), 1 trial. Found 2 Argus bugs; 0 false heals (only because nothing healed).
- **PRs:** #1 to #11 merged on `main`.

## Who does what (7 Dec 2026)

### Pending from you (Abhishek)
Only you can do these. Sorted by how hard they block the critical path.

| Priority | ID | What you do | Unblocks | Blocks demo? |
| --- | --- | --- | --- | --- |
| **P0 critical** | **P3-4** | Apply `argus-fixes/0001` and `0002` to Skopaq-AI/skopaq, merge, send the merged SHA | P3-7 re-pin → P3-8/P3-9 → **M1** | Yes — no trustworthy patched re-run without this |
| **P0 critical** | **P0-5** | Register Mac Mini as runner (`self-hosted, macOS, ollama`); set `MAC_RUNNER=on`; Docker 4 GB + Ollama + uv + Node 20 | Mac CI, P3-8 (or run P3-8 manually), P4-3/4/6, P3b-6/7 | Yes for live matrix; agents can still build harness offline |
| High | **P0-4** | Branch protection on `main` (require PR + status checks; block force push) | Safer agent work | Soft |
| High | **AI review secret** | Add repo secret `ANTHROPIC_API_KEY` (workflow reads only this; see [ai-review.md](ai-review.md)) | Claude PR reviews fire | Soft — workflow already merged; missing key fails the `review` check |
| Medium | **P0-6** | Ask TCS in writing about the open-source side project | Phase 7 / M5 only | No for private demo |
| Medium | **P1-5** | Book first 3 validation conversations | Phase 5 schedule | Later |
| Later | **P2b-4** | Held-out seeds on the Mac Mini only | Contamination guard when public | Later |
| Later | **P5-2, P5-4** | 5 conversations; go/change/stop | M4 | After M3 |
| Later | **P7-6, P7-8** | Runner safety for public; flip repo public | M5 | After M4 |
| Later | **P8-4** | Budget/option decision for heavier models | Phase 8 | Optional |
| Later | **P6b-5** | Send QVAC feedback to Tether if they reply | Optional | Optional |

**Short version for you this week:** (1) land Argus fixes, (2) register Mac runner, (3) branch protection + Anthropic secret. Everything else agents can push without you.

### Agent queue (no wait on you)
Each item is one PR against `main`. Agents work this list while you clear P3-4 / P0-5.

| Order | ID | What | Unblocks |
| --- | --- | --- | --- |
| 1 | **P3b-1** | `forge run --repeat k` with trial index | Aggregates, M2 rigor |
| 2 | **P3-10** | `error_rate` metric | Cleaner scoreboards |
| 3 | **P3b-2** | Aggregates module (CIs, pass^k, p95) | DeepEval/Promptfoo tails |
| 4 | **P2-4** | Planted-bug taxonomy | Larger fixture set |
| 5 | **P2-5** | shop-lite to 12 + 12 | Case count toward 30+30 |
| 6 | **P2-6** | loan-form app 12 + 12 | Case count |
| 7 | **P2-9** | admin-table 6 + 6 | Hits 30+30 |
| 8 | **P3b-3..5, P3b-9, P3b-10** | Integrations, min evidence, budgets, "qualifies" | M2 reporting |
| 9 | **P3-6, P0-7, P2-8** | Per-tier, LICENSES, title_contains (offline Done when) | Hardening |
| 10 | **P3-5** | Model meta code + stubbed tests offline; **Done when** needs a Mac manifest | Offline shipable; Mac validates |
| 11 | **P1-3, P1-4** | Fresh-context design review; Promptfoo granularity decision | Design gate |
| 12 | **P2-7** | Login discovery code + fake-bridge tests offline; Mac discovery check is a follow-up | Offline shipable; Mac validates |
| 13 | **P2b-1..3, P3-11** | Seeded fixtures; healer-guard proposal text | Quality / contamination |

**Not in the no-wait queue:** **P4-2** (parity on real rows) waits for the first live run’s raw rows + manifest. Those live under `/results/` (gitignored); the repo only has the summary in `docs/results/`. Transfer or re-export that data before starting P4-2.

After you finish **P3-4**, agent does **P3-7** (re-pin). After **P0-5** (or a manual Mac session), **[Mac]** tasks: P3-8, P3-9, P3-12, P3b-6, P3b-7, P4-3, P4-4, plus Mac validation for P3-5 / P2-7 and then P4-2 once raw rows exist.

## Needs you (blocking the critical path)
| ID | What | Unblocks |
| --- | --- | --- |
| P3-4 | Apply `argus-fixes/0001` and `0002` to Skopaq-AI/skopaq and merge, or connect a GitHub account with push access there | P3-7 re-pin, P3-8 patched re-run, M1 |
| P0-5 | Register the Mac Mini as a self-hosted runner (`self-hosted, macOS, ollama`), set `MAC_RUNNER=on` | Mac CI lane, P4-6 eval workflow, unattended P3-8 |
| P0-4 | Branch protection on `main` | Safer agent work |
| (secret) | `ANTHROPIC_API_KEY` for Claude PR review (only secret the workflow reads) | Reviews on PRs |
| P0-6 | Ask TCS in writing about the open-source side project | Phase 7 only |

## Milestones
| ID | Milestone | Target | Status |
| --- | --- | --- | --- |
| M0 | Foundation | 30 Nov | done |
| M1 | Trustworthy unattended run on patched Argus | 13 Dec | in progress (blocked on P3-4; P0-5 helps) |
| M2 | Credible ranking (4 models × k=5 × 30 + 30 cases, CIs, tails) | 3 Jan | todo (agent can build rigor + fixtures in parallel) |
| M3 | First report in DeepEval and Promptfoo; `forge report` removed | 10 Jan | todo |
| M4 | Go / change / stop after 5 conversations | 17 Jan | todo (**[you]** conversations) |
| M5 | Public release | after M4 | todo (**[you]** TCS + flip public) |
| M6 | BFSI pack (optional) | after M4 | todo |

## Task board

### Phase 0: Set up
| ID | Task | Owner | Status | Where |
| --- | --- | --- | --- | --- |
| P0-1 | Repo, scaffold, CLAUDE.md, Cursor rules | agent | done | `main` |
| P0-2 | Hosted CI (lint, mypy, unit + coverage 3.11/3.12, validate, self-test) | agent | done | PR #8 |
| P0-3 | Argus pinned (`03427e2`) | agent | done | `targets/argus/target.yaml` |
| P0-4 | **[you]** Branch protection | you | todo | |
| P0-5 | **[you] [Mac]** Self-hosted runner | you | todo | |
| P0-6 | **[you]** TCS contract check | you | todo | |
| P0-7 | `LICENSES.md` | agent | todo | |

### Phase 1: Design
| ID | Task | Owner | Status | Where |
| --- | --- | --- | --- | --- |
| P1-1 | Design docs (harness, integrations, rigor, runners); eval-harness v2 with full schemas and formulas | agent | done | `docs/design/`, PR #14 |
| P1-2 | Result row and manifest schema v1 | agent | done | PR #10 |
| P1-6 | `run_id` on rows (gap G13) | agent | todo | |
| P1-3 | Fresh-context review | agent | todo | |
| P1-4 | Promptfoo granularity decision | agent | todo | |
| P1-5 | **[you]** Book 3 validation conversations | you | todo | |

### Phase 2: Fixtures
| ID | Task | Owner | Status | Where |
| --- | --- | --- | --- | --- |
| P2-1 | shop-lite, 3 + 3 variants, self-test | agent | done | PR #1 |
| P2-2 | TodoMVC answer key | agent | done | PR #1 |
| P2-3 | Answer keys versioned and hashed | agent | done | PR #1 |
| P2-4 | Planted-bug taxonomy | agent | todo | |
| P2-5 | shop-lite to 12 + 12 | agent | todo | |
| P2-6 | loan-form app, 12 + 12 | agent | todo | |
| P2-7 | Discovery behind login (offline code + fake bridge; Mac discovery follow-up) | agent | todo | |
| P2-8 | `title_contains` assertion | agent | todo | |
| P2-9 | admin-table app, 6 + 6 | agent | todo | |

### Phase 2b: Seeded fixtures
| ID | Task | Owner | Status |
| --- | --- | --- | --- |
| P2b-1 | Design note | agent | todo |
| P2b-2 | Renderer, `forge fixture render --seed` | agent | todo |
| P2b-3 | Self-test over 10 seeds in CI | agent | todo |
| P2b-4 | **[you]** Held-out seeds | you | todo |

### Phase 3: Harness core and patched Argus
| ID | Task | Owner | Status | Where |
| --- | --- | --- | --- | --- |
| P3-1 | Store, metrics, bridge, fixture server, `forge run` | agent | done | PR #1 |
| P3-2 | First live run, 2 × 3B, $0 | Mac | done | PR #3, [results](results/2026-11-30-first-live-run.md) |
| P3-3 | Argus fixes written (208 Argus tests pass) | agent | done | project files `argus-fixes/` |
| P3-4 | **[you]** Land Argus fixes upstream | you | blocked: no push access to Skopaq-AI/skopaq from agents | |
| P3-5 | Quant, context, temperature, digest per model (offline stubs OK; Done when needs Mac manifest) | agent | todo | |
| P3-6 | Per-tier model assignment | agent | todo | |
| P3-7 | Re-pin Argus to the fixed commit | agent | todo (needs P3-4) | |
| P3-8 | **[Mac]** Re-run anchors on patched pin | Mac | todo (needs P3-7, P0-5 or manual Mac run) | |
| P3-9 | **[Mac]** Determinism check | Mac | todo | |
| P3-10 | `error_rate` metric | agent | in progress: in `cases.summarize` and `forge.aggregate`; integrations not yet | PR #14 |
| P3-11 | Argus healer-guard proposal text | agent | todo (you post the issue) | |
| P3-12 | **[Mac]** One cloud reference run | Mac | todo | |
| P3-13 | Heal initial-status guard (gap G5, decision D3) | agent | todo | |
| P3-14 | Generate-call errors as cases; `valid_spec_rate` excludes errors (gaps G8, G14) | agent | todo | |

### Phase 3b: Evaluation rigor
| ID | Task | Owner | Status | Where |
| --- | --- | --- | --- | --- |
| P3b-0 | `forge.stats` | agent | done | PR #5 |
| P3b-1 | `--repeat k` with trial index | agent | todo | |
| P3b-2 | Aggregates module | agent | done (`forge.aggregate`; trial-aware, waits on P3b-1 for real repeats) | PR #14 |
| P3b-3 | Aggregates in DeepEval and Promptfoo | agent | todo | |
| P3b-4 | Minimum evidence rule | agent | in progress: evidence label in `forge.aggregate`; `min_cases` not yet in target.yaml | PR #14 |
| P3b-5 | Case-count check | agent | todo | |
| P3b-6 | **[Mac]** Verify candidate set v1 | Mac | todo | |
| P3b-7 | **[Mac]** Candidate-set run | Mac | todo | |
| P3b-8 | Router and cascade policies | agent | todo | |
| P3b-9 | Stage time budgets | agent | todo | |
| P3b-10 | "Qualifies" verdict | agent | todo | |

### Phase 4: First report
| ID | Task | Owner | Status | Where |
| --- | --- | --- | --- | --- |
| P4-1 | Cases, DeepEval metrics, Promptfoo provider, parity test | agent | done | PR #5 |
| P4-2 | Parity on real rows | agent | blocked: needs first-run rows + manifest (not in checkout; `/results/` gitignored) | |
| P4-3 | **[Mac]** Real Promptfoo run | Mac | todo | |
| P4-4 | **[Mac]** Real DeepEval run | Mac | todo | |
| P4-5 | Remove `forge report` | agent | todo | |
| P4-6 | Mac eval workflow | agent | todo (needs P0-5) | |
| P4-7 | Findings write-up | agent | todo | |

### Phase 5 to 8
| Phase | Owner mix | Status |
| --- | --- | --- |
| 5. Validate and decide (P5-1..4) | agent prep + **[you]** conversations and decision | todo |
| 6. BFSI pack (P6-1..6), optional | agent + Mac | todo |
| 6b. QVAC runtime (P6b-1..5), optional | agent + Mac; **[you]** Tether reply | assessed only ([report](assessments/qvac.md)) |
| 7. Open source (P7-1..8) | agent docs + **[you]** public flip | todo |
| 8. Heavier models on external compute (P8-1..5), optional | agent + **[you]** budget decision | todo; needs a decision first |

## Next up for an agent (no blockers)
Gap list with evidence: [design/gap-analysis-2026-12-09.md](design/gap-analysis-2026-12-09.md). In this order; each is one PR:
0. **P1-3** fresh-context review of eval-harness v2; accept or change decisions D1 to D5 (`decisions.md`), then switch the integrations to `forge.aggregate` (**P3b-3**).
1. **P3b-1** `--repeat k` with trial index (`latest_rows` already keys on trial).
2. **P3-13**, **P3-14**, **P1-6** (after D1 to D5).
3. **P2-4** bug taxonomy, then **P2-5** shop-lite to 12 + 12.
4. **P2-6** loan-form app, **P2-9** admin-table app.
5. **P3b-3**, **P3b-4**, **P3b-5**, **P3b-9**, **P3b-10**.
6. **P3-6**, **P0-7**, **P2-8**; **P3-5** offline code (Mac validates Done when).
7. **P1-3**, **P1-4**, **P2-7** offline + fake bridge (Mac discovery later), **P2b-1**, **P3-11**.
Skip **P4-2** until first-run raw rows/manifest are available.

## Done log
| Date | What | Where |
| --- | --- | --- |
| 9 Dec | Gap analysis (26 gaps); eval-harness v2 (schemas, formulas, aggregation, report sections); `forge.aggregate` (Wilson on distinct cases, pass^k, worst fixture, evidence, call-level p50/p95, error rate); `latest_rows` keys on trial | PR #14 |
| 7 Dec | Ownership split: you vs agent vs Mac; progress/roadmap refreshed after PRs #10–#11 | PR #12 |
| 3 Dec | Automated AI PR review (Claude Code Action); needs `ANTHROPIC_API_KEY` | PR #11 |
| 1 Dec | P1-2 result/manifest schema v1 (`forge.schema`); store validates on write; v0 rows still load | PR #10 |
| 1 Dec | Roadmap rewritten with task IDs, acceptance criteria, metric rationale, dependency graph, risks and an optional heavier-models phase; progress tracker restructured | PR #9 |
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
| 7 Dec | 4.6 (unchanged) | same | same | same |
