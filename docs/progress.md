# Progress tracker

Updated: 2026-12-02. Update this file in every PR that changes the status of a task. Task IDs, details and acceptance criteria are in [roadmap.md](roadmap.md); reasoning is in [learnings.md](learnings.md); the latest honest score is in [assessments/slm-forge-self-assessment.md](assessments/slm-forge-self-assessment.md).

Status values: `done`, `in progress`, `blocked` (on what), `todo`. **[you]** = needs Abhishek. **[Mac]** = needs the Mac Mini with Ollama.

## Current state (2 Dec 2026)
- **Self-assessment:** 4.6 / 10 (shop-lite now 12+12 heal pairs; still need loan-form + admin-table for 30+30). Target ≥6.5 at M2.
- **Milestone:** M0 done. Building fixtures and rigor; upstream Argus deferred.
- **Code:** shop-lite v2 (12 cosmetic + 12 bug); planted-bug taxonomy. Parallel branches hold `--repeat k`, `error_rate`, aggregates, licenses.
- **CI:** hosted lane green. Mac lane not registered yet.
- **Evidence so far:** 1 live run on v1 fixtures; v2 ready for next Mac run.
- **PRs:** #1 to #10 merged; this branch is P2-5 (includes P2-4).

## Needs you (optional / later)
| ID | What | Unblocks |
| --- | --- | --- |
| P0-5 | **[Mac]** Self-hosted runner | Live model runs |
| P0-4 | Branch protection on `main` | Safer agent work |
| Open PRs | Bot cannot create PRs (`must be a collaborator`) | Merge queue |

## Milestones
| ID | Milestone | Target | Status |
| --- | --- | --- | --- |
| M0 | Foundation | 30 Nov | done |
| M1 | Trustworthy unattended run on patched Argus | 13 Dec | deferred (upstream) |
| M2 | Credible ranking (4 models × k=5 × 30 + 30 cases, CIs, tails) | 3 Jan | in progress |
| M3 | First report in DeepEval and Promptfoo; `forge report` removed | 10 Jan | todo |
| M4 | Go / change / stop after 5 conversations | 17 Jan | todo |
| M5 | Public release | after M4 | todo |
| M6 | BFSI pack (optional) | after M4 | todo |

## Task board

### Phase 2: Fixtures
| ID | Task | Status | Where |
| --- | --- | --- | --- |
| P2-1 | shop-lite, 3 + 3 variants, self-test | done | PR #1 |
| P2-2 | TodoMVC answer key | done | PR #1 |
| P2-3 | Answer keys versioned and hashed | done | PR #1 |
| P2-4 | Planted-bug taxonomy | done | this PR |
| P2-5 | shop-lite to 12 + 12 | done | this PR |
| P2-6 | loan-form app, 12 + 12 | todo | |
| P2-7 | Discovery behind login | todo | |
| P2-8 | `title_contains` assertion | todo | |
| P2-9 | admin-table app, 6 + 6 | todo | |

### Parallel agent branches
| ID | Task | Branch |
| --- | --- | --- |
| P3b-1 + P3-10 + P3b-2 | repeat, error_rate, aggregates | `cursor/p3b-2-aggregates-99aa` |
| P0-7 | LICENSES.md | `cursor/p0-7-licenses-99aa` |
| P3-11 | Heal-guard proposal | `cursor/p3-11-heal-guard-proposal-99aa` |

## Next up for an agent (no blockers)
1. **P2-6** loan-form 12+12, then **P2-9** admin-table 6+6.
2. Merge P3b-2 branch, then **P3b-3** / **P3b-4**.
3. **P3-5**, **P3-6**, **P2-8**, **P4-2**.

## Done log
| Date | What | Where |
| --- | --- | --- |
| 2 Dec | P2-5 shop-lite v2: 12+12 heal pairs + P2-4 taxonomy | this PR |
| 2 Dec | P3b-2 aggregates (with P3b-1, P3-10) on parallel branch | `cursor/p3b-2-aggregates-99aa` |
| 1 Dec | P1-2 result/manifest schema v1 | PR #10 |
| 30 Nov | Foundation through first live run | PRs #1–#8 |

## Score history
| Date | Self-assessment | Models tested | Distinct heal cases per model | Repeats |
| --- | --- | --- | --- | --- |
| 30 Nov | 4.6 | 2 | 6 (3+3) on shop-lite v1 | 1 |
