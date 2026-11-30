# SLM Forge roadmap and detailed phase plans

As of 30 Nov 2026. Owner: Abhishek. Repo stays **private** until the open-source checklist at the end passes.

**Direction:** SLM Forge tests **the AI inside a product, not the product**. It answers *is this model good enough for this step of an AI agent's job?*, scored by product outcomes: did the generated test run, did it catch the planted bug, did a heal hide a real bug. Argus (the Skopaq self-healing E2E engine) is the first agent under test. SLM Forge plugs into DeepEval and Promptfoo (and reuses RAGAS for documents) instead of building its own runner UI and reports. See [framework-integrations.md](design/framework-integrations.md), [evaluation-rigor.md](design/evaluation-rigor.md) and the live [progress tracker](progress.md).

## Scope note (30 Nov)

We stay with **small models only** (about 4B parameters or fewer) that fit an 8 GB Mac Mini, picked by written criteria rather than ad hoc ([evaluation-rigor.md](design/evaluation-rigor.md) §1). No 7B/8B comparison is planned. What we learn goes back to Argus as upstream fixes. Everything we learn is logged in [learnings.md](learnings.md).

## At a glance

| Phase | Dates (target) | Outcome | Gate | Status |
| --- | --- | --- | --- | --- |
| 0. Set up | 30 Nov to 6 Dec | Repo, CI, rules, decisions | Both CI lanes green; TCS answer requested | In progress |
| 1. Design | 7 to 13 Dec | `docs/design/eval-harness.md` reviewed | Reviewed design; schemas frozen at v1 | Drafted |
| 2. Fixtures | 14 to 20 Dec | Fixture apps + answer keys + planted breaks | Every variant behaves as labelled (self-test) | shop-lite + TodoMVC done |
| 3. Harness core | 21 Dec to 3 Jan | `forge run` drives Argus per stage per model | 3 local + 1 cloud model run unattended; re-run same scores | First live run done (3B models, PR #3) |
| 2b. Fresh fixtures | With Phase 3b | Fixtures randomized from a seed (ids, labels, prices), held-out seeds | Same planted meaning, different surface each seed | Not started |
| 3b. Rigor | 21 Dec to 3 Jan | Candidate set v1, `--repeat k`, pass^k, Wilson CIs, p95 latency | ≥30 bug + 30 cosmetic cases per model; tail measures in every report | Stats module done |
| 4. First report | 4 to 10 Jan | Results in DeepEval and Promptfoo (no own report engine) | A Promptfoo matrix you'd put in the Argus README | Integrations done; `forge report` frozen |
| 5. Validate + decide | 11 to 17 Jan | Report shown to 5 people; go/change/stop | One "run it on mine", or a clear pivot | Not started |
| 6. BFSI pack (optional) | 18 Jan onward | Document pack: RAGAS faithfulness + our field and trap checks | Same report quality as Argus | Not started |
| 6b. QVAC runner (optional) | With Phase 6 | Same models on Ollama and QVAC, side by side | Runtime recorded in every row; QVAC numbers reproducible | Assessed ([report](assessments/qvac.md)) |
| 7. Open source | When gate passes | Public repo, Apache-2.0 | Open-source checklist all ticked | Not started |

Milestones: **M1** first unattended Argus run (end of Phase 3). **M2** first report (end of Phase 4). **M3** public release (Phase 7).

---

## Phase 0: Set up (week 0)

**Objective:** a clean, private repo that any agent (Cursor or Claude Code) can work in safely.

| Task | Est. | Done when |
| --- | --- | --- |
| Create private GitHub repo `slm-forge`, push scaffold | 0.5 h | `main` exists with this scaffold |
| Branch protection on `main`: PRs required, CI must pass | 0.5 h | Direct push to main refused |
| Hosted CI: ruff (+format), mypy (strict), pytest+coverage on 3.11/3.12, target validate, fixture selftest | done | Green on every push |
| Register M1 Mac Mini as self-hosted runner, labels `self-hosted, macOS, ollama`; set repo variable `MAC_RUNNER=on` | 1 h | `ollama list` job green |
| Pull the candidate models on the Mac Mini, record tags and sizes in `LICENSES.md` | 1 h | Table filled |
| Pin Argus: clone `Skopaq-AI/skopaq` at a fixed commit, record SHA in `targets/argus/target.yaml` | 0.5 h | SHA recorded |
| TCS: read moonlighting, IP and non-solicit clauses; ask in writing | 1 h | Request sent; answer logged in `docs/decisions.md` |
| Cursor setup: open repo, confirm `.cursor/rules` loads `CLAUDE.md` | 0.5 h | Agent quotes the rules back |

**Gate:** both CI lanes green; TCS request sent; Argus SHA pinned.

## Phase 1: Design (week 1)

**Objective:** freeze what we measure and how, before writing more code.

| Task | Est. | Done when |
| --- | --- | --- |
| Review `docs/design/eval-harness.md` (target schema, answer-key schema, result schema, metrics, report) | 2 h | Every open question answered |
| Fresh-context review (Elephant-Goldfish): a reviewer with no history attacks the design | 1 h | Findings resolved or logged |
| Decide model shortlist per tier from Mac Mini RAM | done | Small models only (≤4B, 8 GB Mac Mini): qwen2.5:3b, llama3.2:3b; 1 cloud reference |
| Book the first 3 of 10 validation conversations (QA leads, test-automation people) | 1 h | 3 dates in calendar |

**Gate:** design reviewed; schemas tagged `v1`; 3 conversations booked.

## Phase 2: Fixtures (week 2)

**Objective:** apps where we know the right answer, so scores mean something.

| Task | Est. | Done when |
| --- | --- | --- |
| `shop-lite` demo app (login, catalogue, cart, checkout) with answer key | done | `flows.yaml`, `specs.yaml`, `variants.yaml` |
| Planted variants: 3 cosmetic breaks (should heal), 3 real bugs (must fail) | done | Listed in `variants.yaml` |
| Fixture self-test: reference specs pass on `healthy`, fail on every variant, in a real browser | done | `forge fixture selftest` green (cloud); re-run on Mac Mini |
| Second demo app (form-heavy, e.g. a loan or claim application form) | 3 h | Same three files |
| TodoMVC answer key (discover + generate only; no variants) | 1 h | `flows.yaml` |
| Version answer keys (`answer_key_version`) and hash them into results | done | Hash appears in every result row |

**Gate:** every variant behaves as labelled; answer keys versioned.

## Phase 3: Harness core (weeks 3 to 4)

**Objective:** one command runs every stage for every model, unattended and reproducibly.

| Task | Est. | Done when |
| --- | --- | --- |
| Result store: JSONL per run + run manifest (models, Argus SHA, answer-key hash, machine, seed, time) | done | Unit tested |
| Metrics: flow recall/precision, valid-spec rate, healthy-pass rate, assertion coverage, heal success, false-heal rate, latency, tokens, cost | done | Unit tested with known answers |
| Argus bridge: runs inside the Argus container, sets model tiers, calls discover / plan / run_test / heal, prints JSON | done | Integration test against real Argus code (canned LLM) green |
| Fixture server with variant switching | done | Unit tested |
| `forge run`: models × fixtures × stages, budget guard, resumable | done | Fake-bridge end-to-end test green |
| First live run on Mac Mini with 1 local model | done | `docs/results/2026-11-30-first-live-run.md` (PR #3) |
| Fix the two Argus bugs found in the live run (upstream PR) | done | Patches ready; Argus PR needs push access |
| Re-run both 3B models on the patched Argus pin | 1 h | Before/after table in the results doc |
| Full run: up to 3 small local models (≤4B) + 1 cloud reference | 3 h | M1 reached |
| Determinism check: re-run, compare scores | 1 h | Same scores, or noise documented |

**Gate:** M1; re-run reproduces.

## Phase 4: First report (week 5), through DeepEval and Promptfoo

We no longer build our own report engine. Results show up where teams already look.

| Task | Est. | Done when |
| --- | --- | --- |
| `forge.cases`: one scored case per discovery, spec and heal; parity with the old scoring | done | Parity test green |
| DeepEval metrics (`DiscoveryCoverage`, `SpecExecutability`, `HealSuccess`, `BugCatch`) and a loader | done | Unit tests green; `deepeval test run targets/argus/evals/test_deepeval.py` |
| Promptfoo provider and assertions, plus `targets/argus/evals/promptfooconfig.yaml` | done | Unit tests green with the fake bridge |
| Run Promptfoo for real on the Mac Mini against the first live run's models | 1 h | Matrix screenshot in the results doc |
| Remove `forge report` once both paths match the live-run numbers | 1 h | Old report code deleted |
| Write the findings paragraph by hand (what a QA lead should conclude) | 1 h | Reviewed fresh |

**Gate:** M2; a Promptfoo matrix and DeepEval run you'd put in the Argus README.

## Phase 3b: Evaluation rigor

**Objective:** numbers a sceptical QA lead would trust. Details: [evaluation-rigor.md](design/evaluation-rigor.md).

| Task | Est. | Done when |
| --- | --- | --- |
| `forge.stats`: Wilson interval, pass^k, any-fail over k, p95, worst group | done | Unit and property tests green |
| Candidate set v1 written down with criteria; tags verified with `ollama pull` | 1 h | Table in evaluation-rigor.md marked verified |
| `forge run --repeat k` with a `trial` index on every row | 2 h | pass^5 and p95 latency in DeepEval/Promptfoo output |
| Scale shop-lite variants to ≥30 bug and ≥30 cosmetic cases (more variants × reference specs) | 3 h | Fixture self-test green |
| Second demo app (form-heavy) | 3 h | Self-test green |
| Router policy run: per-tier assignment and a cascade with escalation rate and cost per success | 2 h | One policy row next to single models |
| "Insufficient evidence" label when cases are below the minimum | 0.5 h | Shown in assertions' reasons |

**Gate:** every reported rate has a CI; tail measures shown; candidate set justified.

## Phase 2b: Fresh fixtures (contamination guard)

| Task | Est. | Done when |
| --- | --- | --- |
| Seeded generator for fixture surface (ids, labels, prices, copy) that keeps planted meanings | 4 h | Same answer key passes for 10 seeds |
| Held-out seed set, never published | 0.5 h | Seeds stored outside the repo |

## Phase 5: Validate and decide (week 6)

| Task | Est. | Done when |
| --- | --- | --- |
| Show the report in 5 of 10 conversations (Mom Test rules: ask about their past, not your idea) | 5 h | Notes in `docs/validation/` |
| Log every question asked; turn repeated ones into report changes | 1 h | Issues opened |
| Decide go / change / stop, record why | 0.5 h | Entry in `docs/decisions.md` |

**Gate:** one "run this on our app", or a clear reason to change direction.

## Phase 6: BFSI pack (optional, if tokens allow)

Follows the document-pack design in the full plan: models return fields as JSON, 50 documents (at least 15 real public ones), traps in about 30%, judge-agreement check on 20 hand labels. Reuses the run, store and report engine.

## Phase 6b: QVAC runner (optional)

**Objective:** run document-pack models on Tether's QVAC SDK as well as Ollama, so a report can show whether a score comes from the model or the runtime. Background: [QVAC assessment](assessments/qvac.md). Design: [runners note](design/runners.md).

| Task | Est. | Done when |
| --- | --- | --- |
| Runtime plug-in interface in core (`complete` with schema, seed, temperature, stats) | 2 h | Ollama runtime passes the existing tests through it |
| `runtimes/qvac/bridge.mjs` on `@qvac/sdk` pinned to 0.25.0, with `fallbackSrc` always set | 3 h | Contract test with a tiny GGUF green |
| Pre-warm `~/.qvac` on the Mac Mini; report cold load apart from latency | 1 h | Cold and warm numbers in separate report rows |
| Re-run the invoice case from the assessment as a golden-set item in both runtimes | 1 h | Same 10-trial table produced by `forge run` |
| Security gate: `npm audit` clean or zod advisory (GHSA-mrhx-c7xc-m3w5) logged as accepted | 0.5 h | Entry in `docs/decisions.md` |
| Send the feedback list from the assessment to Tether if they respond to the application | 0.5 h | Sent, date logged |

**Gate:** the same model scored on both runtimes, with runtime and version in every row.

## Phase 7: Open source

See the checklist below. Only after the TCS answer allows it.

---

## Best practices we follow

**Repository**
- `main` is protected; all work lands through small PRs with CI green.
- Conventional commit subjects (`feat:`, `fix:`, `test:`, `docs:`); one logical change per commit.
- Decisions that change a metric, threshold, schema or scope go in `docs/decisions.md` in the same PR.
- `uv.lock` committed; dependency updates in their own PRs.

**Code**
- Python 3.11+, typed, `mypy --strict`, `ruff`.
- Core (`src/forge/`) never names an app or domain; a test enforces it.
- Pure functions for metrics, so they are unit-testable with known answers.
- No network or model calls in unit tests; use the fake bridge.

**Evaluation hygiene**
- Every number carries its manifest: model tag, Argus SHA, answer-key hash, machine, seed, timestamp.
- Stage isolation: heal is scored with reference specs, not with each model's own generated specs, so a weak generator doesn't hide a strong healer.
- Planted real bugs make "pass" the wrong answer; that is the false-heal check.
- Cloud spend is capped per run (`budget_usd`) and cloud models are used only as a reference.
- Results from different answer-key versions are never compared.

**Security**
- No secrets in the repo; `.env` is ignored; CI uses repository secrets.
- Self-hosted runner: dedicated macOS user, repo-scoped, and (once public) approval required for outside contributors' workflows.
- Public or synthetic data only. Never TCS or client data.

**Working with agents (Cursor / Claude Code)**
- Start each session by reading `CLAUDE.md`, this roadmap and `docs/decisions.md`.
- Design non-trivial work in `docs/design/` first; review in a fresh context.
- An agent may not change a metric or answer key and the code that scores it in the same PR.

## Open-source readiness checklist

- [ ] Written TCS answer permits it
- [ ] `LICENSE` (Apache-2.0) and `NOTICE` added; `LICENSES.md` lists every model and fixture licence
- [ ] `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`
- [ ] Secret scan of full history is clean
- [ ] Self-hosted runner requires approval for fork PRs
- [ ] README states scope, limits, and "public or synthetic data only"
- [ ] First report published with the command to reproduce it
- [ ] Issue templates: bug, new target, new domain pack
