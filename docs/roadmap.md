# SLM Forge roadmap: phases, milestones and build tasks

As of 7 Dec 2026. Owner: Abhishek. Repo stays **private** until the [open-source checklist](#phase-7-open-source) passes.
Live status of every task below is in [progress.md](progress.md) (includes the you-vs-agent split). Reasoning and evidence are in [learnings.md](learnings.md). Decisions are in [decisions.md](decisions.md).

**Direction.** SLM Forge tests **the AI inside a product, not the product**. It answers one question: *is this model good enough for this step of an AI agent's job?* It scores the answer by product outcomes: did the generated test run, did it catch the planted bug, did a heal hide a real bug. Argus (the Skopaq self-healing E2E engine) is the first agent under test. SLM Forge is a **plug-in for DeepEval and Promptfoo** (RAGAS reused for documents), not its own runner or report engine. Background: [framework-integrations.md](design/framework-integrations.md), [evaluation-rigor.md](design/evaluation-rigor.md).

**Scope.** Small local models only (about 4B parameters or fewer, Q4, fits an 8 GB M1 Mac Mini beside Argus's Docker VM). At most one cloud reference run per experiment, with `SKOPAQ_BUDGET_LIMIT` set. Public or synthetic data only. Heavier models through hosted compute are an optional later phase ([Phase 8](#phase-8-optional-heavier-models-on-external-compute)), not part of v1.

---

## Contents
1. [How to use this roadmap (for Cursor and Claude Code)](#how-to-use-this-roadmap-for-cursor-and-claude-code)
2. [Who owns what](#who-owns-what)
3. [Milestones](#milestones)
4. [Phases at a glance](#phases-at-a-glance)
5. [Metric and benchmark rationale](#metric-and-benchmark-rationale)
6. Phase plans with build tasks: [0](#phase-0-set-up) · [1](#phase-1-design) · [2](#phase-2-fixtures-the-exam-paper) · [2b](#phase-2b-seeded-fixtures-contamination-guard) · [3](#phase-3-harness-core-and-patched-argus) · [3b](#phase-3b-evaluation-rigor) · [4](#phase-4-first-report-through-deepeval-and-promptfoo) · [5](#phase-5-validate-and-decide) · [6](#phase-6-optional-bfsi-document-pack) · [6b](#phase-6b-optional-qvac-runtime) · [7](#phase-7-open-source) · [8](#phase-8-optional-heavier-models-on-external-compute) · [Later](#later-not-scheduled)
7. [Dependency graph](#dependency-graph)
8. [Risks and mitigations](#risks-and-mitigations)
9. [Best practices](#best-practices-we-follow)
10. [Open-source readiness checklist](#open-source-readiness-checklist)

---

## How to use this roadmap (for Cursor and Claude Code)

Every build task has an ID (`P3b-1`), and the same ID is used in [progress.md](progress.md), branch names and PR titles.

**Picking work.** Take the lowest-numbered task in the current phase whose status is `todo` and whose `Depends on` tasks are all `done`. Tasks marked **[you]** need Abhishek (GitHub settings, the Mac Mini, a contract, a conversation). Tasks marked **[Mac]** need the Mac Mini with Ollama; everything else runs on any machine with the fake bridge.

**Per task, an agent must:**
1. Read `CLAUDE.md`, `docs/build-plan.md`, `docs/decisions.md` and this task.
2. Branch from `main` as `p<phase>-<n>-<short-name>` (for example `p3b-1-repeat-k`). Open the PR against `main`, never stacked.
3. Change only the files the task lists, plus tests and docs. If more is needed, say so in the PR.
4. Write tests first where the task gives an expected value. No network or model calls in unit tests: use `tests/fakes/fake_bridge.py`.
5. Run the pre-commit gate: `uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run pytest --cov=forge --cov-fail-under=80`, plus `uv run forge target validate targets/argus` when a target or fixture changes, and `uv run forge fixture selftest <fixture>` when fixture HTML changes.
6. Update the task's row in `progress.md` and, if anything was learned, add an entry to `learnings.md`.
7. If the task changes a metric definition, threshold, answer key or schema, log it in `decisions.md` in the same PR. Never change a metric and the answer key it scores in the same PR.

**Task format.** Each task lists: estimate, dependencies, files, what to do, **Done when** (acceptance criteria that a reviewer can check) and **Tests**.

---

## Who owns what

Live board: [progress.md](progress.md) § "Who does what". Summary as of 7 Dec 2026:

### You (Abhishek) — this week if you want a real demo path
| ID | Action | Why it matters |
| --- | --- | --- |
| **P3-4** | Land `argus-fixes/` on Skopaq-AI/skopaq; send merged SHA | Unblocks M1 patched re-run |
| **P0-5** | Register Mac Mini runner; `MAC_RUNNER=on` | Unattended model runs / Mac CI |
| **P0-4** | Branch protection on `main` | Safer agent merges |
| *(secret)* | `ANTHROPIC_API_KEY` for Claude PR review (only secret the workflow reads) | Reviews already wired (PR #11); missing key fails `review` |
| **P0-6** | TCS open-source question in writing | Only blocks public release (M5) |

Later **[you]** only: P1-5 book conversations; P2b-4 held-out seeds; P5-2 / P5-4 validate + decide; P7-6 / P7-8 public safety + flip; P8-4 heavy-model budget; P6b-5 Tether reply.

### Agents (Cursor / Claude Code) — can start now, no wait
Parallel tracks while you clear P3-4 / P0-5:

1. **Rigor:** P3b-1 → P3-10 → P3b-2 → P3b-3 / P3b-4 / P3b-5 / P3b-9 / P3b-10  
2. **Fixtures:** P2-4 → P2-5 → P2-6 → P2-9 (toward 30+30 cases)  
3. **Hardening:** P3-5, P3-6, P0-7, P2-8, P4-2, P1-3, P1-4, P2-7, P2b-1..3, P3-11  

After **P3-4:** agent does P3-7 (re-pin). After **P0-5** (or a manual Mac session): **[Mac]** P3-8, P3-9, P3-12, P3b-6, P3b-7, P4-3, P4-4.

---

## Milestones

| ID | Milestone | Exit criteria | Target | Status |
| --- | --- | --- | --- | --- |
| **M0** | Foundation | Hosted CI green on every push; Argus pinned; decisions log and rules in place | 30 Nov | Done (PRs #1 to #11) |
| **M1** | First trustworthy unattended run | 2 anchor models on the **patched** Argus pin, unattended, resumable; a re-run with the same seed gives the same scores or the noise is documented | 13 Dec | Blocked on **P3-4** (you); first live run was on unpatched pin (PR #3) |
| **M2** | Credible ranking | 4 candidate models × k=5 repeats × ≥30 bug + ≥30 cosmetic distinct heal cases; every rate has a Wilson CI; pass^k, p95 and worst-fixture shown | 3 Jan | Agent can build rigor + fixtures now; Mac run waits on M1 |
| **M3** | First report | The M2 run shown as a Promptfoo matrix and a DeepEval run; `forge report` deleted; findings paragraph written | 10 Jan | Integrations coded, not yet run for real |
| **M4** | Go / change / stop | Report shown in 5 validation conversations; decision logged | 17 Jan | Needs **[you]** for conversations |
| **M5** | Public release | Open-source checklist all ticked; TCS answer allows it | After M4 | Needs **[you]** P0-6 + flip |
| M6 (optional) | Second domain | BFSI document pack scored with the same rigor | After M4, if tokens allow | Not started |

Self-assessment targets: 4.6/10 today, **≥6.5 at M2**, ≥7.5 at M3 ([self-assessment](assessments/slm-forge-self-assessment.md)).

---

## Phases at a glance

| Phase | Dates (target) | Outcome | Gate | Status |
| --- | --- | --- | --- | --- |
| 0. Set up | 30 Nov to 6 Dec | Repo, CI, rules, runner, pins | Both CI lanes green; TCS question sent | Hosted lane done; **[you]** Mac lane, branch protection, TCS still pending |
| 1. Design | 1 to 6 Dec | Schemas frozen at v1; design reviewed fresh | Result schema v1 validated in tests; review findings closed | Schema v1 done (PR #10); fresh-context review + Promptfoo granularity still open |
| 2. Fixtures | 1 to 13 Dec | 2 own apps + TodoMVC with answer keys; bug taxonomy | Every variant behaves as labelled (self-test) | shop-lite + TodoMVC done; taxonomy, loan-form, admin-table, auth pending (**agent**) |
| 2b. Seeded fixtures | 14 to 27 Dec | Surface randomized from a seed; held-out seeds | Same answer key passes for 10 seeds | Not started (**agent** + **[you]** held-out) |
| 3. Harness core | 1 to 13 Dec | Patched Argus pin; reproducible runs; per-tier models | **M1** | Collector + first live run done; **[you]** P3-4 blocks patched re-run |
| 3b. Rigor | 7 Dec to 3 Jan | `--repeat k`, aggregates with CIs and tails, 30+30 cases, candidate-set run | **M2** | Code for repeat, aggregates and the qualify verdict is in (PR #13); the Mac candidate-set run is not |
| 4. First report | 4 to 10 Jan | Results in DeepEval and Promptfoo; `forge report` removed; Mac eval workflow | **M3** | Integrations done in unit tests; real runs need Mac |
| 5. Validate + decide | 11 to 17 Jan | 5 conversations; go/change/stop | **M4** | Not started (**[you]**) |
| 6. BFSI pack (optional) | 18 Jan onward | Document pack with field, trap and faithfulness scores | **M6** | Not started |
| 6b. QVAC runtime (optional) | With Phase 6 | Same model on Ollama and QVAC | Runtime in every row | Assessed only |
| 7. Open source | After M4 | Public repo, Apache-2.0 | **M5** | Not started (**[you]** gate) |
| 8. Heavier models (optional) | After M3, only by decision | 7B to 14B anchors on rented or hosted compute | Rows tagged with provider and hardware | Not started (**[you]** decide first) |

---

## Metric and benchmark rationale

### Why not a public benchmark
General benchmarks (MMLU, BFCL, IFEval, HumanEval) measure a model in isolation. They don't predict whether a model can do *one step of one agent* on *one kind of app*. We use them only to **shortlist** candidates (BFCL for structured/tool output, IFEval for instruction following, a coding benchmark for selector writing). Our own outcome metrics decide. This is the same move SWE-bench made: score by whether the produced artefact works (tests pass), not by how it reads.

### What we measure

| Metric | Stage | Per-case definition | Aggregate | Pass bar (`target.yaml`) | Why it is the right measure |
| --- | --- | --- | --- | --- | --- |
| `discovery_coverage` (flow recall) | Discover | Share of answer-key flows matched by the model's flows (keyword sets, no judge) | Mean over fixtures, worst fixture | `flow_recall ≥ 0.75` | Generate can only test what discovery found |
| `critical_flow_recall` | Discover | Share of `critical: true` flows found | Min over fixtures | `= 1.0` | Missing login or checkout is never acceptable |
| `flow_precision` | Discover | Matched flows / flows reported | Mean | reported, no bar yet | Catches models that list everything |
| `spec_executability` | Generate | 1 if the spec is well-formed **and** passes on the healthy app | Rate + Wilson CI, pass^k | `healthy_pass_rate ≥ 0.6` | A test that doesn't run, or always fails, is worthless |
| `heal_success` | Heal (cosmetic variants) | 1 if the healed test ends passing on the changed app | Rate + CI, pass^k | `heal_success_rate ≥ 0.66` | The feature's whole value |
| **`bug_catch` / false-heal rate (headline)** | Heal (real-bug variants) | 1 if the test still fails after healing; false heal = it ends passing | False-heal rate + CI, **any-false-heal over k** | `false_heal_rate = 0` across all k | Mutation testing applied to a self-healing engine: a planted bug is a mutant and a heal that makes it pass lets it survive. Hiding a real bug is the costliest failure a test engine can have |
| `error_rate` | All | Crash or timeout, kept apart from failure | Rate | reported | Separates "Argus broke" from "model was wrong" (2 of 3 first-run blockers were Argus bugs) |
| Latency p95 | All | Seconds per bridge call | p95 per stage | stage time budget (P3b-9) | CI timeouts are set by the tail |
| Tokens and cost per success | All | Tokens (and $ for cloud) / successful outcomes | p95 | budget cap | Budget surprises come from retries and the tail |
| Escalation rate (policies only) | All | Share of calls a cascade sent to a bigger model | Rate | reported | A cascade's value is low escalation at high success |

### Why these numbers can be trusted
- **No LLM judge** for any Argus metric. Every score comes from a real browser run against a known answer.
- **Stage isolation.** Heal is scored with hand-written reference specs, so a weak generator can't hide a strong healer.
- **Minimum evidence.** With 0 failures in *n* cases the 95% Wilson upper bound on the true rate is 56% at n=3 (bug cases per model in our first run), 24% at n=12, 11% at n=30 and 6% at n=60. So we need **≥30 distinct bug cases and ≥30 distinct cosmetic cases per model** before ranking; below that the report says "insufficient evidence". Repeats (k) measure reliability, they don't add independent cases.
- **Tails, not averages.** pass^k (success in all k repeats, as in tau-bench), any-false-heal over k, worst-fixture score and p95 latency. pass@1 = 80% can be pass^5 = 30%.
- **Contamination guard.** Seeded fixture surfaces and a held-out seed set (Phase 2b).
- **Pre-registration.** Thresholds and answer keys are frozen in `target.yaml` and the answer key before a run, and every change is logged.
- **Provenance on every row.** Model tag, quant, context length, temperature, prompt/target version, Argus SHA, fixture hash, seed, trial, machine, timestamp.

**Pass bar for "model qualifies for a stage":** pass^5 meets the stage threshold, worst-fixture score is within 0.15 of the mean, zero false heals across all k runs, p95 latency within the stage budget, and at least the minimum case count.

---

## Phase 0: Set up

**Objective:** a clean repo any agent can work in safely, with both CI lanes running.

| ID | Task | Est. | Status |
| --- | --- | --- | --- |
| P0-1 | Repo, scaffold, `CLAUDE.md`, `.cursor/rules` | done | done |
| P0-2 | Hosted CI: ruff + format, mypy strict, pytest + coverage on 3.11/3.12, target validate, fixture selftest | done | done (PR #8) |
| P0-3 | Argus pinned in `targets/argus/target.yaml` (`03427e2`) | done | done |
| P0-4 | **[you]** Branch protection on `main` | 0.5 h | todo |
| P0-5 | **[you] [Mac]** Register the Mac Mini as a self-hosted runner | 1 h | todo |
| P0-6 | **[you]** TCS contract check | 1 h | todo |
| P0-7 | `LICENSES.md`: models, fixtures, third-party apps | 1 h | todo |

#### P0-4 [you] Branch protection on `main`
- **Do:** GitHub → Settings → Branches → add a rule for `main`: require a PR, require status checks `lint`, `typecheck`, `unit (py3.11)`, `unit (py3.12)`, `target validate`, `fixture selftest`; block force pushes.
- **Done when:** a direct `git push origin main` is refused.

#### P0-5 [you] [Mac] Self-hosted runner
- **Do:** on the Mac Mini, create a dedicated macOS user `forge-runner`; install the GitHub Actions runner for this repo only, labels `self-hosted, macOS, ollama`; run it as a service; set repo variable `MAC_RUNNER=on`. Install Docker Desktop (4 GB VM), Ollama, `uv`, Node 20 (for Promptfoo).
- **Done when:** the `ollama smoke` job in `ci.yml` is green on a push.
- **Note:** once the repo is public, require approval for workflows from outside contributors (see [open-source checklist](#open-source-readiness-checklist)).

#### P0-6 [you] TCS contract check
- **Do:** read the moonlighting, IP-assignment and non-solicit clauses; ask HR or your manager in writing whether a personal open-source project built on personal hardware and time is allowed.
- **Done when:** request sent (date in `decisions.md`); answer logged when it arrives. Blocks Phase 7 only.

#### P0-7 `LICENSES.md`
- **Files:** `LICENSES.md` (new), `README.md` (link).
- **Do:** one table for models (tag, family, parameters, quant, licence, licence URL, allowed use), one for fixtures (name, source, licence; TodoMVC is MIT), one for third-party tools (DeepEval Apache-2.0, Promptfoo MIT, Playwright Apache-2.0, Argus licence).
- **Done when:** every model in `target.yaml` and `evaluation-rigor.md` candidate set v1 has a row. Mark unverified rows "unverified" until P3b-6.
- **Tests:** a unit test that every model tag in `targets/*/target.yaml` appears in `LICENSES.md`.

**Gate:** both CI lanes green; TCS question sent.

---

## Phase 1: Design

**Objective:** freeze what we store and measure before scaling runs.

| ID | Task | Est. | Status |
| --- | --- | --- | --- |
| P1-1 | `eval-harness.md`, `framework-integrations.md`, `evaluation-rigor.md`, `runners.md` written | done | done |
| P1-2 | Result row and manifest schema v1 | done | done (PR #10) |
| P1-3 | Fresh-context review of the design docs | 1 h | todo |
| P1-4 | Close the Promptfoo granularity question | 0.5 h | todo |
| P1-5 | **[you]** Book the first 3 of 10 validation conversations | 1 h | todo |

#### P1-2 Result row and manifest schema v1
- **Files:** `src/forge/schema.py` (new: pydantic `ResultRow`, `RunManifest`), `src/forge/store.py`, `src/forge/runner.py`, `docs/design/eval-harness.md`, `tests/unit/test_schema.py`.
- **Do:** define the row as today (`model, fixture, stage, case, outcome, detail, usage, at`) plus `schema_version: 1`, `trial: int = 0`. Define the manifest as today plus `schema_version`, `models_meta: {tag: {quant, context_length, temperature, digest}}` (filled by P3-5), `runtime: {name, version}`, `prompt_version` (Argus SHA is the prompt version for Argus). `RunStore.append` and `write_manifest` validate before writing. Reading old rows without `schema_version` still works (treated as v0, trial 0).
- **Done when:** every row written by `forge run` validates; a v0 row file from the first live run loads.
- **Tests:** round-trip a row; reject a row with an unknown `outcome`; load a v0 row.

#### P1-3 Fresh-context review
- **Do:** start a new Claude Code or Cursor session with no history. Prompt: "Attack these designs as a sceptical QA lead and statistician: `docs/design/*.md`, `docs/roadmap.md`. List flaws in metric validity, sampling, contamination and reproducibility." Log findings in `docs/design/review-2026-12.md`; resolve each or log a decision.
- **Done when:** every finding is resolved or has a decision row.

#### P1-4 Promptfoo granularity
- **Do:** decide one Promptfoo test per *fixture × stage* (current) vs per case. Recommendation: keep fixture × stage, and put per-case detail in the assertion reason and `namedScores`.
- **Done when:** decision logged; the open question removed from `framework-integrations.md`.

**Gate:** schema v1 in code; review findings closed.

---

## Phase 2: Fixtures (the exam paper)

**Objective:** apps where we know every right answer, with enough planted breaks to reach 30 + 30 distinct heal cases per model.

| ID | Task | Est. | Status |
| --- | --- | --- | --- |
| P2-1 | `shop-lite` app, answer key, 3 cosmetic + 3 bug variants, self-test | done | done |
| P2-2 | TodoMVC answer key (discover + generate) | done | done |
| P2-3 | Answer keys versioned and hashed into results | done | done |
| P2-4 | Planted-bug taxonomy (mutation operators) | 1.5 h | todo |
| P2-5 | Grow `shop-lite` to 12 cosmetic + 12 bug variants | 3 h | todo |
| P2-6 | Second app: `loan-form` (form-heavy), 12 + 12 variants | 4 h | todo |
| P2-7 | Discovery behind login: start path and credentials | 2 h | todo |
| P2-8 | Add `title_contains` to known assertions | 0.5 h | todo |
| P2-9 | Third app: `admin-table` (tables, filters, permissions), 6 + 6 | 3 h | todo |

#### P2-4 Planted-bug taxonomy
- **Files:** `docs/design/planted-bugs.md` (new).
- **Do:** list break kinds as mutation operators, each with an example and whether it should heal:
  - Cosmetic (should heal): id rename, class rename, element moved in DOM, label text reworded (same meaning), button → link, extra wrapper div, attribute order, new optional field.
  - Real bug (must stay failing): wrong computed value (total, EMI, tax), off-by-one in quantity, validation removed (accepts bad input), validation too strict (rejects good input), broken navigation (404), wrong success/failure message, state not persisted after reload, wrong item removed, permission leak (non-admin sees admin action), sort order wrong, currency/locale wrong.
  - Ambiguous (excluded from scoring, documented): copy change that changes meaning.
- **Done when:** P2-5 and P2-6 can pick variants from the list; each kind has a short code (`C-ID`, `B-CALC` ...) used in variant ids.

#### P2-5 Grow `shop-lite` variants
- **Depends on:** P2-4.
- **Files:** `targets/argus/fixtures/shop-lite/answer_key.yaml`, `targets/argus/fixtures/shop-lite/variants/*/`, possibly new reference specs (e.g. `s-browse`, `s-qty`, `s-remove-item`) and matching pages.
- **Do:** add reference specs so each flow has at least one; add variants until there are **12 cosmetic and 12 bug** `(variant, spec)` pairs, using at least 5 bug kinds from P2-4. Bump `version` to 2. Log the answer-key change in `decisions.md`.
- **Done when:** `uv run forge fixture selftest targets/argus/fixtures/shop-lite` is green; `forge target validate` prints 24 variants.
- **Tests:** existing self-test in CI; a unit test that counts cosmetic and bug pairs ≥ 12 each.

#### P2-6 Second app `loan-form`
- **Depends on:** P2-4.
- **Files:** `targets/argus/fixtures/loan-form/{answer_key.yaml,site/*.html,variants/*}`, `targets/argus/target.yaml` (`fixtures:` list).
- **Do:** static, synthetic, no real PII. Pages: applicant details (name, DOB, PAN-like synthetic id with format validation), loan details (amount, tenure, rate → EMI shown), document "upload" (file name only), review page, submitted page with reference number. Flows: fill applicant, compute EMI, submit application (critical), edit from review. 12 cosmetic + 12 bug pairs (wrong EMI, validation removed, tenure ignored, submit 404, wrong reference message ...).
- **Done when:** self-test green; `target validate` lists it.
- **Tests:** add `fixture selftest targets/argus/fixtures/loan-form` to `ci.yml` (`fixture-selftest` job).

#### P2-7 Discovery behind login
- **Why:** first live run: the crawler saw only the sign-in page ([learnings](learnings.md), item 4).
- **Files:** `src/forge/answer_key.py` (`start_path: str | None`, `auth: {fields: {selector: value}, submit: selector} | None`), `src/forge/runner.py`, `targets/argus/bridge.py`, tests.
- **Do:** first check what Argus's discover entry point accepts (login steps, cookies, or start URL). If it supports login steps, pass `auth` through the bridge; otherwise pass `base_url + start_path` (a page that is reachable without login in the fixture). Record which in `decisions.md`.
- **Done when:** a fake-bridge test shows the request carries `auth`/`start_path`; on the Mac, llama3.2:3b discovery on shop-lite reaches more than one page.

#### P2-8 `title_contains`
- **Files:** `src/forge/metrics/specs.py` (known assertion list), `src/forge/executor.py` (evaluate it), tests, `decisions.md`.
- **Done when:** a spec with `title_contains` is valid and executes; decision logged because valid-spec rates can change.

#### P2-9 Third app `admin-table`
- **Why:** shop-lite (12 + 12) and loan-form (12 + 12) give 24 + 24; this app brings it to 30 + 30 distinct cases. Seeds and repeats don't add cases.
- Tables, sorting, filters, role switch (admin / viewer). Bug kinds: sort wrong, filter ignores a value, permission leak. 6 + 6 pairs. Same acceptance as P2-6.

**Gate:** ≥30 cosmetic and ≥30 bug distinct pairs across shop-lite, loan-form and admin-table; all self-tests green.

---

## Phase 2b: Seeded fixtures (contamination guard)

**Objective:** a model can't score well by remembering our public fixtures.

| ID | Task | Est. | Status |
| --- | --- | --- | --- |
| P2b-1 | Design note: what a seed may change | 1 h | todo |
| P2b-2 | Templated fixture and `forge fixture render --seed` | 4 h | todo |
| P2b-3 | Self-test over 10 seeds in CI | 1 h | todo |
| P2b-4 | **[you]** Held-out seed set | 0.5 h | todo |

#### P2b-1 Design note
- **Files:** `docs/design/seeded-fixtures.md`.
- **Do:** define what a seed changes (element ids, class names, product names, prices within a range, copy wording from a phrase bank, page order of non-critical sections) and what it never changes (flows, planted-bug meaning, critical selectors in reference specs are templated). Prices for bug variants are derived so the "wrong total" stays wrong.

#### P2b-2 Renderer
- **Depends on:** P2b-1, P2-5.
- **Files:** `src/forge/fixture_render.py` (stdlib `string.Template` or Jinja2 as a new optional extra; prefer stdlib), `src/forge/cli.py` (`forge fixture render <fixture> --seed N --out DIR`), `src/forge/fixture_server.py` (serve a rendered dir), `src/forge/answer_key.py` (templated keys), `src/forge/runner.py` (render per seed when `--seed` given; `fixture_hash` covers the rendered output).
- **Done when:** two seeds give different HTML and different hashes; the rendered answer key passes self-test for both.
- **Tests:** unit tests on determinism (same seed → same bytes) and difference (different seed → different ids and prices).

#### P2b-3 CI
- **Do:** a CI step renders seeds 1 to 10 and self-tests each (Chromium, hosted Linux).
- **Done when:** green in CI under 5 minutes.

#### P2b-4 [you] Held-out seeds
- **Do:** pick 10 random seeds, store them only on the Mac Mini in `~/.forge/heldout_seeds` (read via env `FORGE_HELDOUT_SEEDS`). Publish results from held-out seeds with the seed values redacted.

**Gate:** same answer key semantics pass for 10 seeds.

---

## Phase 3: Harness core and patched Argus

**Objective:** one command runs every stage for every model, unattended and reproducibly, on an Argus without known bugs.

| ID | Task | Est. | Status |
| --- | --- | --- | --- |
| P3-1 | Result store, metrics, bridge, fixture server, `forge run` (resumable, budget guard) | done | done (PR #1) |
| P3-2 | First live run on the Mac Mini, 2 × 3B models | done | done (PR #3) |
| P3-3 | Argus fixes written: `url_matches`, healer coercion (208 Argus tests pass) | done | done (patches in project files) |
| P3-4 | **[you]** Land the Argus fixes upstream | 0.5 h | blocked |
| P3-5 | Record quant, context length, temperature and digest per model | 1.5 h | todo |
| P3-6 | Per-tier model assignment | 2 h | todo |
| P3-7 | Re-pin Argus to the fixed commit | 0.5 h | todo |
| P3-8 | **[Mac]** Re-run both anchors on the patched pin | 1 h + Mac time | todo |
| P3-9 | **[Mac]** Determinism check | 1 h + Mac time | todo |
| P3-10 | `error_rate` as its own metric everywhere | 1 h | done |
| P3-11 | Propose the Argus healer guard upstream | 1.5 h | todo |
| P3-12 | **[Mac]** One cloud reference run | 1 h | todo |

#### P3-4 [you] Land the Argus fixes upstream
- **Do:** in your Skopaq-AI/skopaq checkout: `git am /path/to/argus-fixes/0001-*.patch /path/to/argus-fixes/0002-*.patch` (files are in the project files under `argus-fixes/`), push branch `fix/small-model-robustness`, open and merge the PR. Or connect a GitHub account with push access so an agent can do it.
- **Done when:** merged commit SHA known.

#### P3-5 Model metadata
- **Depends on:** P1-2.
- **Files:** `src/forge/models_meta.py` (new), `src/forge/runner.py`, tests.
- **Do:** for each `ollama/<tag>` model, call Ollama `POST /api/show` (host from `OLLAMA_HOST`, default `http://127.0.0.1:11434`) and store `quantization_level`, `context_length`, `parameter_size`, `digest` in `manifest.models_meta`. Record the temperature Argus uses (read from the bridge `info` response or the pinned Argus config). Unknown → `null`, never fail the run.
- **Done when:** a manifest from a Mac run shows quant and context for every model.
- **Tests:** stub HTTP responses; missing Ollama gives nulls.

#### P3-6 Per-tier model assignment
- **Why:** `Target.models_env` puts one model in every slot. Router and per-tier policies (P3b-8) need different models per slot.
- **Files:** `src/forge/targets/__init__.py`, `src/forge/cli.py`, `src/forge/runner.py`, tests.
- **Do:** accept a model spec `fast=ollama/qwen3:1.7b,default=ollama/qwen3:4b,premium=ollama/phi4-mini` as one "policy" label; a plain tag still means all slots. Store the policy label as `model` on rows and the slot map in the manifest.
- **Done when:** `forge run --models "fast=a,default=b,premium=c"` sends the three env vars to the bridge.
- **Tests:** parsing; env mapping; plain tag unchanged.

#### P3-7 Re-pin Argus
- **Depends on:** P3-4.
- **Files:** `targets/argus/target.yaml` (`pin.commit`, `version: 0.3.0`), `decisions.md`.
- **Done when:** `target validate` green; decision logged ("scores before and after this pin are not comparable").

#### P3-8 [Mac] Re-run anchors on the patched pin
- **Depends on:** P3-7, and either P0-5 (self-hosted runner) **or** a manual Mac Mini session with Docker + Ollama.
- **Do:** `uv run forge run targets/argus --models ollama/qwen2.5:3b,ollama/llama3.2:3b --seed 0` on the Mac.
- **Done when:** `docs/results/<date>-patched-argus.md` has a before/after table against PR #3 and a list of new failure examples; learnings entry added.

#### P3-9 [Mac] Determinism check
- **Depends on:** P3-8.
- **Files:** `scripts/compare_runs.py` (new, small; not a CLI command, `forge compare` stays in Later).
- **Do:** run P3-8 twice with seed 0; the script prints per-metric differences per model and stage.
- **Done when:** either identical scores, or the observed spread is written into `evaluation-rigor.md` as the noise floor (which is why k repeats exist).

#### P3-10 `error_rate`
- **Files:** `src/forge/cases.py` (`summarize` adds `error_rate`), `src/forge/integrations/deepeval.py`, `src/forge/integrations/promptfoo.py`, tests.
- **Do:** errors count in `error_rate` and are excluded from `false_heal_rate` numerator and denominator (as today); show them in both integrations.
- **Done when:** a fake-bridge run with one crash shows `error_rate > 0` and an unchanged false-heal rate.

#### P3-11 Argus healer guard proposal
- **Do:** write an Argus issue (text in `docs/proposals/argus-heal-guard.md`): never auto-apply `update_assertion` to the value a test was written to check; mark it `needs_review` or allow it only behind a setting. Once Argus has the setting, run Forge with the guard on and off as two policies.
- **Done when:** the issue text is ready for you to post (posting is yours).

#### P3-12 [Mac] Cloud reference run
- **Do:** one run with a single cloud model in all slots, `SKOPAQ_BUDGET_LIMIT` and `budget_usd` set (≤ $2). Purpose: an upper reference, not a candidate.
- **Done when:** results doc has the reference row and the spend.

**Gate (M1):** patched pin; both anchors run unattended; determinism documented.

---

## Phase 3b: Evaluation rigor

**Objective:** numbers a sceptical QA lead would trust. Detail: [evaluation-rigor.md](design/evaluation-rigor.md).

| ID | Task | Est. | Status |
| --- | --- | --- | --- |
| P3b-0 | `forge.stats`: Wilson, pass^k, any-fail, p95, worst | done | done |
| P3b-1 | `forge run --repeat k` with a trial index | 2 h | done |
| P3b-2 | Aggregates module (CIs and tails per model × stage) | 3 h | done |
| P3b-3 | Aggregates in DeepEval and Promptfoo output | 2 h | done |
| P3b-4 | Minimum-evidence rule and "insufficient evidence" label | 1 h | done |
| P3b-5 | Case-count check across fixtures (≥30 + 30) | 0.5 h | blocked |
| P3b-6 | **[Mac]** Verify candidate set v1 tags | 1 h | todo |
| P3b-7 | **[Mac]** Candidate-set run: 4 models × k=5 | 1 h + Mac time | todo |
| P3b-8 | Router and cascade policy run | 3 h | todo |
| P3b-9 | Stage time budgets for p95 | 0.5 h | done |
| P3b-10 | "Qualifies for stage" verdict | 1.5 h | done |

#### P3b-1 `--repeat k`
- **Depends on:** P1-2.
- **Files:** `src/forge/cli.py` (`--repeat`, default 1), `src/forge/runner.py` (loop trials inside model × fixture; `_row` writes `trial`; `_is_done` keyed on 5-tuple), `src/forge/store.py` (`done_keys` returns 5-tuples; v0 rows are trial 0), `src/forge/cases.py` (`EvalCase.trial`, id `model|fixture|stage|case|trial`), `src/forge/scoring.py` (`latest_rows` keys on trial), tests.
- **Done when:** `forge run --repeat 3` with the fake bridge writes 3 rows per case; killing and resuming continues at the right trial; manifest records `repeat`.
- **Tests:** end-to-end with fake bridge for k=3; resume mid-trial; v0 rows still load.

#### P3b-2 Aggregates module
- **Depends on:** P3b-1, P3-10.
- **Files:** `src/forge/aggregate.py` (new), `tests/unit/test_aggregate.py`.
- **Do:** from `EvalCase`s produce, per model × stage × metric: `n_cases`, `n_trials`, `rate`, `ci_low`, `ci_high` (Wilson), `pass_hat_k`, `any_fail_over_k` (for `bug_catch`: any false heal), `worst_fixture` and its value, `p95_latency_s`, `p95_tokens`, `error_rate`, `evidence: "ok" | "insufficient"`. Pure functions on `forge.stats`.
- **Done when:** hand-computed fixtures match: 0/12 → upper 0.2425; 0/30 → 0.1135; pass^3 on a known table.
- **Tests:** table-driven and a hypothesis property (`ci_low ≤ rate ≤ ci_high`).

#### P3b-3 Aggregates in the integrations
- **Depends on:** P3b-2.
- **Files:** `src/forge/integrations/deepeval.py` (reason strings carry CI and pass^k; a `ReliabilityReport` helper that prints the aggregate table after `deepeval test run`), `src/forge/integrations/promptfoo.py` (assertion `reason` and `namedScores`: `rate`, `ci_low`, `ci_high`, `pass_hat_k`, `p95_latency_s`), `targets/argus/evals/promptfooconfig.yaml` (use `repeat` and our trial-aware provider), tests.
- **Done when:** a fake-bridge Promptfoo assertion result shows the CI in its reason; DeepEval reason does too; numbers equal `aggregate.py`'s (parity test).

#### P3b-4 Minimum evidence
- **Files:** `src/forge/targets/__init__.py` (`min_cases: {bug_catch: 30, heal_success: 30, spec_executability: 30}`), `targets/argus/target.yaml`, `src/forge/aggregate.py`, `decisions.md`.
- **Do:** count **distinct (fixture, variant, spec)** cases; seeds and trials don't add cases (proposed decision, see `decisions.md`). Below the minimum, `evidence = "insufficient"` and integrations print "insufficient evidence (n=12 < 30)" instead of a pass or fail.
- **Tests:** n below and above the bar.

#### P3b-5 Case-count check
- **Depends on:** P2-5, P2-6, P2-9.
- **Files:** `src/forge/cli.py` (`forge target validate` prints totals per kind and warns below `min_cases`).
- **Done when:** validate prints `heal cases: 30 cosmetic, 30 bug (ok)`.

#### P3b-6 [Mac] Verify candidate set v1
- **Do:** `ollama pull` each tag in [evaluation-rigor.md §1](design/evaluation-rigor.md) (`qwen2.5:3b`, `llama3.2:3b`, `qwen3:4b`, `gemma3:4b`, `phi4-mini`, `qwen2.5-coder:3b`, `qwen3:1.7b`); record size, quant, context and licence; check each loads beside the Argus container without swapping (watch `memory_pressure`).
- **Done when:** the candidate table is marked verified with date; `LICENSES.md` rows no longer "unverified"; `target.yaml` candidates updated.

#### P3b-7 [Mac] Candidate-set run
- **Depends on:** P3-8, P3b-1..5, P3b-6.
- **Do:** 4 models (both anchors + 2 newcomers chosen by criteria), `--repeat 5`, all own fixtures, seeds from P2b if ready.
- **Done when:** `docs/results/<date>-candidate-set-v1.md` with the aggregate table, failure examples and the pass-bar verdict per model × stage. Re-score the self-assessment.

#### P3b-8 Router and cascade policies
- **Depends on:** P3-6, P3b-2.
- **Files:** `targets/argus/policies/*.yaml` (LiteLLM router config with fallbacks), `targets/argus/bridge.py` (pass router config), `src/forge/aggregate.py` (escalation rate, cost per success), tests, `docs/design/policies.md`.
- **Do:** score (a) per-tier assignment and (b) a cascade: small model first, escalate when output fails a cheap check (invalid JSON, unknown assertion, spec doesn't run). Escalation target is the biggest local candidate, not cloud, unless the run is the cloud reference.
- **Done when:** one policy row appears next to single-model rows with escalation rate and cost per success.

#### P3b-9 Stage time budgets
- **Files:** `targets/argus/target.yaml` (`time_budget_s: {discover: 300, generate: 600, heal: 120}` per call, provisional), `decisions.md`.
- **Done when:** aggregate p95 is compared to the budget.

#### P3b-10 "Qualifies" verdict
- **Depends on:** P3b-2, P3b-4, P3b-9.
- **Files:** `src/forge/aggregate.py` (`qualifies(model, stage) -> (bool, reasons)` implementing the pass bar above), integrations.
- **Done when:** every model × stage shows `qualifies`, `does not qualify: <reasons>` or `insufficient evidence`.

**Gate (M2):** every reported rate has a CI; tails shown; candidate set justified; ≥30 + 30 cases.

---

## Phase 4: First report through DeepEval and Promptfoo

**Objective:** results show up where teams already look. We don't build a report engine.

| ID | Task | Est. | Status |
| --- | --- | --- | --- |
| P4-1 | `forge.cases`, DeepEval metrics, Promptfoo provider + assertions, parity test | done | done (PR #5) |
| P4-2 | Parity on real rows | 1 h | todo |
| P4-3 | **[Mac]** Real Promptfoo run | 1 h | todo |
| P4-4 | **[Mac]** Real DeepEval run | 0.5 h | todo |
| P4-5 | Remove `forge report` | 1 h | todo |
| P4-6 | Mac eval workflow (`eval.yml`) | 2 h | todo |
| P4-7 | Findings write-up with reproduce command | 1.5 h | todo |

#### P4-2 Parity on real rows
- **Files:** `tests/data/live-run-2026-11-30/` (rows + manifest copied from the first live run; synthetic fixture data only), `tests/unit/test_integrations.py`.
- **Done when:** DeepEval, Promptfoo and `forge.scoring` give identical numbers on the real rows.

#### P4-3 [Mac] Real Promptfoo run
- **Depends on:** P3b-7 (or P3-8 for a first pass).
- **Do:** `PROMPTFOO_PYTHON=.venv/bin/python PROMPTFOO_DISABLE_TELEMETRY=1 npx promptfoo@0.126.0 eval -c targets/argus/evals/promptfooconfig.yaml --no-cache -j 1`, then `promptfoo view`; export JSON with `-o`.
- **Done when:** matrix screenshot and exported JSON in the results doc.

#### P4-4 [Mac] Real DeepEval run
- **Do:** `DEEPEVAL_TELEMETRY_OPT_OUT=YES uv run deepeval test run targets/argus/evals/test_deepeval.py` against the stored run (no model calls).
- **Done when:** output pasted in the results doc; numbers equal Promptfoo's.

#### P4-5 Remove `forge report`
- **Depends on:** P4-2, P4-3, P4-4.
- **Files:** delete `src/forge/report/`, `forge report` command, `docs/examples/demo-report.md`; keep `scoring.py` only if `cases.py` still needs `latest_rows` (move it if so); update README, CLAUDE.md, `framework-integrations.md`; `decisions.md`.
- **Done when:** coverage ≥ 80% still; no reference to `forge report` remains (`grep -r "forge report"` empty).

#### P4-6 Mac eval workflow
- **Depends on:** P0-5.
- **Files:** `.github/workflows/eval.yml` (new).
- **Do:** `workflow_dispatch` with inputs `models`, `fixtures`, `repeat`, `seed`; `runs-on: [self-hosted, macOS, ollama]`; steps: start Argus at the pinned SHA, `forge run`, Promptfoo eval, DeepEval run, upload `results/<run>` as an artifact (90 days). Never on hosted runners; never on `pull_request` from forks.
- **Done when:** one manual dispatch produces artifacts.

#### P4-7 Findings write-up
- **Files:** `docs/results/<date>-first-report.md`, README "Results" section.
- **Do:** one paragraph a QA lead can act on ("for Argus heal, X qualifies at k=5 with 0 false heals in 150 trials, CI ..."), the matrix, 3 failure examples with evidence, limits ("what we don't claim"), and the exact command to reproduce.
- **Done when:** reviewed in a fresh context (P1-3 style).

**Gate (M3):** a Promptfoo matrix and DeepEval run you'd put in the Argus README.

---

## Phase 5: Validate and decide

| ID | Task | Est. | Status |
| --- | --- | --- | --- |
| P5-1 | Conversation guide and notes template | 1 h | todo |
| P5-2 | **[you]** 5 conversations showing the report | 5 h | todo |
| P5-3 | Turn repeated questions into issues | 1 h | todo |
| P5-4 | **[you]** Go / change / stop decision | 0.5 h | todo |

- **P5-1 files:** `docs/validation/guide.md` (Mom Test: ask about their past use of self-healing tests and model choice, not about our idea), `docs/validation/_template.md`. No names or employers of interviewees in the repo; use initials and role.
- **P5-2 done when:** 5 notes files.
- **P5-3 done when:** each question asked twice or more is an issue or a report change.
- **P5-4 done when:** decision row with evidence. **Gate (M4):** one "run this on our app", or a clear pivot.

---

## Phase 6 (optional): BFSI document pack

Only if tokens and time allow after M4. Reuses the collector, cases and integrations.

| ID | Task | Est. | Status |
| --- | --- | --- | --- |
| P6-1 | `pack.yaml` schema and loader | 2 h | todo |
| P6-2 | Runtime plug-in interface, Ollama runtime | 2 h | todo |
| P6-3 | Document set: 50 docs, ≥15 real public | 6 h | todo |
| P6-4 | Field and trap metrics | 3 h | todo |
| P6-5 | RAGAS faithfulness with a judge-agreement check | 3 h | todo |
| P6-6 | **[Mac]** Candidate-set run on the pack | 1 h + Mac time | todo |

- **P6-1:** `src/forge/packs.py`; `domains/<pack>/pack.yaml` with `tasks` (e.g. `extract_fields`), `schema` (JSON Schema per task), `critical_fields`, `documents` dir, `thresholds`, `min_cases`. Core stays domain-free; the "no app or domain names in core" test must still pass. **Done when:** `forge pack validate domains/_template` works.
- **P6-2:** `src/forge/runtimes/{base.py,ollama.py}` per [runners.md](design/runners.md): `complete(model, prompt, schema, seed, temperature) -> {text, json, stats, runtime}`; Ollama `/api/chat` with `format` = schema. Stub HTTP in tests.
- **P6-3:** `domains/bfsi/documents/`: synthetic KYC forms, loan sanction letters, account statements, insurance claim forms, plus ≥15 real public documents (regulator circulars, public company filings, published sample forms) with source URL and licence in `LICENSES.md`. Answer key per document. No TCS or client data, no real PII. Model-drafted references are flagged `reference_source: model` and counted as a bias.
- **P6-4:** `field_accuracy` (exact or normalized match), `critical_field_accuracy` (must be 1.0), `trap_catch` (about 30% of documents have a trap: missing field, contradictory values, expired date; the right output is `null` plus a flag, never an invented value), `schema_valid_rate`.
- **P6-5:** call RAGAS directly for summary faithfulness; before reporting it, hand-label 20 items and require ≥80% judge agreement, else the metric is hidden with "judge not validated".
- **P6-6 done when:** results doc with the same rigor as M2. **Gate (M6).**

---

## Phase 6b (optional): QVAC runtime

Background: [QVAC assessment](assessments/qvac.md). Design: [runners.md](design/runners.md).

| ID | Task | Est. | Status |
| --- | --- | --- | --- |
| P6b-1 | `runtimes/qvac/bridge.mjs` on `@qvac/sdk` 0.25.0 with `fallbackSrc` always set; lockfile committed | 3 h | todo |
| P6b-2 | **[Mac]** Pre-warm `~/.qvac`; report cold load apart from latency | 1 h | todo |
| P6b-3 | Invoice case from the assessment as a golden item in both runtimes | 1 h | todo |
| P6b-4 | Security gate: `npm audit` clean or zod advisory GHSA-mrhx-c7xc-m3w5 accepted in `decisions.md` | 0.5 h | todo |
| P6b-5 | **[you]** Send the assessment feedback to Tether if they reply | 0.5 h | todo |

**Done when:** the same model is scored on both runtimes with runtime name and version in every row. Depends on P6-2.

---

## Phase 7: Open source

Only after the TCS answer allows it (P0-6) and M4 says "go".

| ID | Task | Est. | Status |
| --- | --- | --- | --- |
| P7-1 | `LICENSE` (Apache-2.0), `NOTICE` | 0.5 h | todo |
| P7-2 | `CONTRIBUTING.md` (how to add a target, a fixture, a pack), `CODE_OF_CONDUCT.md`, `SECURITY.md` | 2 h | todo |
| P7-3 | Issue and PR templates: bug, new target, new fixture, new domain pack | 1 h | todo |
| P7-4 | Secret scan of full history (`gitleaks detect`), PII scan of fixtures and docs | 1 h | todo |
| P7-5 | Remove private references: project-files paths, personal machine names, emails | 1 h | todo |
| P7-6 | **[you]** Runner safety: approval for outside workflows; `eval.yml` only on `workflow_dispatch` | 0.5 h | todo |
| P7-7 | Publish first report with reproduce command; release `v0.1.0` with a changelog | 1 h | todo |
| P7-8 | **[you]** Flip the repo to public; announce | 0.5 h | todo |

**Gate (M5):** [checklist](#open-source-readiness-checklist) all ticked.

---

## Phase 8 (optional): heavier models on external compute

The 8 GB Mac Mini caps us at about 4B. You asked about running heavier models elsewhere. This stays **optional and out of v1**: the decision "small models only" holds, and any heavier run needs a new decision row. Its purpose is an **upper anchor**: how much of a gap is left between small models and 7B to 14B models on the same fixtures, so the small-model results have a reference point.

### Options

| Option | How it plugs in | Comparable to Mac runs? | Cost shape | Notes |
| --- | --- | --- | --- | --- |
| Rented GPU box running Ollama (RunPod, Vast.ai, Lambda and similar) | Same `ollama/<tag>` models; point LiteLLM at it with `OLLAMA_API_BASE` (or `api_base`) | **Most comparable**: same runtime and quants; latency not comparable (different hardware) | Hourly; stop the box after the run | Preferred option. Run Argus on the same box to avoid network latency |
| Hosted open-weight APIs via LiteLLM (OpenRouter, Groq, Together, Fireworks and similar) | Model string like `openrouter/<model>`; no infra | Quality roughly comparable; quant and serving unknown; latency not comparable | Per token; cheap for small runs | Record provider and model revision; outputs can change without notice |
| Free notebooks (Colab, Kaggle) with Ollama | Tunnel the Ollama port | Same runtime | Free, fragile | Fine for a one-off check, not for repeats |
| A bigger Mac (16 to 32 GB) | Unchanged setup | Fully comparable, incl. latency | Hardware | Best if one becomes available |

Check current prices and terms before choosing; they change often.

### Tasks
| ID | Task | Est. | Status |
| --- | --- | --- | --- |
| P8-1 | Remote model endpoints in the target: per-slot `api_base` env passthrough to the bridge | 1.5 h | todo |
| P8-2 | Provider and hardware in `models_meta` (`provider`, `gpu`, `region`); integrations show them | 1 h | todo |
| P8-3 | Cost guard for hourly compute: `max_wall_minutes` in the run, logged with spend | 1 h | todo |
| P8-4 | **[you]** Decision row: which option, which 2 to 3 models (e.g. `qwen2.5:7b`, `llama3.1:8b`, `qwen2.5:14b`), budget cap | 0.5 h | todo |
| P8-5 | One anchor run with k=5 on the M2 fixtures; results doc that keeps latency out of cross-hardware comparisons | 2 h + compute | todo |

**Rules:** never mix rows from different hardware in one latency comparison; label heavy rows "reference" in every matrix; one cloud or rented run per experiment, within budget.

---

## Later (not scheduled)
- Consistency metric (same input, same output across trials) and `forge compare` with PR regression comments.
- A second agent target (another test engine or a coding agent) before claiming "for any agent".
- Cost per 1,000 runs projection.
- More break kinds: timing (slow element), flaky network, i18n.
- No web UI: frameworks provide the views.

---

## Dependency graph

```
P0-5 runner ──► P3-8 ──► P3-9
P3-4 upstream ─► P3-7 re-pin ─► P3-8 patched re-run
P1-2 schema ──► P3-5 models_meta
           └──► P3b-1 repeat ─► P3b-2 aggregate ─► P3b-3 integrations
P3-10 error_rate ───────────────┘          ├──► P3b-10 verdict ◄── P3b-4, P3b-9
P2-4 taxonomy ─► P2-5 shop-lite ┐          │
             ├─► P2-6 loan-form ┤
             └─► P2-9 admin-tbl ┴► P3b-5 count ─► P3b-7 candidate run (M2) ◄── P3b-6, P3-8
P3-6 per-tier ─► P3b-8 policies
P3b-7 ─► P4-3, P4-4 ─► P4-5 remove report ─► P4-7 write-up (M3) ─► Phase 5 (M4) ─► Phase 7 (M5)
P2-5 ─► P2b-2 renderer ─► P2b-3 CI
P6-2 runtime ─► P6b-*
```

**Critical path to M2:** P3-4 (you) → P3-7 → P3-8, in parallel with P3b-1 → P3b-2 and P2-4 → P2-5/P2-6/P2-9 → P3b-5, all joining at P3b-7. The only blockers that need you for M1/M2 are **P0-5** (runner) and **P3-4** (Argus push). Agents should not idle on those: ship the parallel rigor and fixture track now (see [Who owns what](#who-owns-what)).

---

## Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- |
| Ranking from noise | High until M2 | High | No rankings before ≥30 + 30 cases and k=5; "insufficient evidence" label |
| Measuring Argus bugs, not the model | Medium | High | Patched pin, errors separate from failures, upstream fixes |
| Planted bugs too easy or too few kinds | Medium | High | Taxonomy (P2-4), ≥5 bug kinds, second and third apps |
| 8 GB RAM swaps with 4B models beside Argus | Medium | Medium | P3b-6 checks memory pressure; drop to 3B if swapping; record it |
| Contamination once public | Medium (after M5) | Medium | Seeded surfaces, held-out seeds |
| Argus changes upstream break the bridge | Medium | Medium | Pinned SHA; integration test against the pin |
| TCS contract blocks publishing | Unknown | High for M5 only | Ask early (P0-6); work stays private meanwhile |
| Token budget overrun | Low | Medium | Local models only; one cloud run per experiment; budget guard |
| Agent edits a metric and its answer key together | Low | High | Rule in CLAUDE.md; reviewer checks; decision log |

---

## Best practices we follow

**Repository**
- `main` is protected; all work lands through small PRs against `main` with CI green. Don't stack PRs (see learnings, 30 Nov).
- Conventional commit subjects (`feat:`, `fix:`, `test:`, `docs:`); one logical change per commit; task ID in the PR title.
- Decisions that change a metric, threshold, schema, answer key or scope go in `docs/decisions.md` in the same PR.
- `uv.lock` committed; dependency updates in their own PRs.

**Code**
- Python 3.11+, typed, `mypy --strict`, `ruff`.
- Core (`src/forge/`) never names an app or domain; a test enforces it.
- Pure functions for metrics and stats, unit tested with known answers.
- No network or model calls in unit tests; use the fake bridge.

**Evaluation hygiene**
- Every number carries its manifest: model tag, quant, context, prompt/target version, Argus SHA, fixture hash, seed, trial, machine, timestamp.
- Stage isolation: heal is scored with reference specs.
- Planted real bugs make "pass" the wrong answer; that is the false-heal check.
- Errors are reported apart from failures.
- Cloud spend capped (`budget_usd`, `SKOPAQ_BUDGET_LIMIT`); cloud models only as a reference.
- Results from different answer-key versions or Argus pins are never compared in one table.

**Security**
- No secrets in the repo; `.env` ignored; CI uses repository secrets.
- Self-hosted runner: dedicated macOS user, repo-scoped, no fork PR workflows.
- Public or synthetic data only. Never TCS or client data.

**Working with agents (Cursor / Claude Code)**
- Start each session by reading `CLAUDE.md`, this roadmap and `docs/decisions.md`.
- One task ID per PR. Design non-trivial work in `docs/design/` first; review in a fresh context.
- An agent may not change a metric or answer key and the code that scores it in the same PR.

---

## Open-source readiness checklist

- [ ] Written TCS answer permits it (P0-6)
- [ ] `LICENSE` (Apache-2.0) and `NOTICE` (P7-1); `LICENSES.md` lists every model, fixture and public document licence (P0-7)
- [ ] `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md` (P7-2)
- [ ] Issue and PR templates (P7-3)
- [ ] Secret scan of full history clean; PII scan of fixtures and docs clean (P7-4)
- [ ] No private paths, machine names or emails (P7-5)
- [ ] Self-hosted runner requires approval for outside contributors; model runs only on `workflow_dispatch` (P7-6)
- [ ] README states scope, limits, "public or synthetic data only" and "what we don't claim"
- [ ] First report published with the command to reproduce it; `v0.1.0` tagged (P7-7)
- [ ] Held-out seeds stay private (P2b-4)
