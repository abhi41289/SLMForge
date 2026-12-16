# Learnings log

A running record of what we learned building SLM Forge and why the plan changed. Newest first. Add an entry whenever a run, review or decision teaches us something. Decisions themselves go in [decisions.md](decisions.md); this file holds the reasoning and evidence behind them.

---

## 2026-12-16: No minimum is not the same as enough

**What changed.** Discovery keeps no case floor, by decision. Before this, a metric with no floor reported evidence `ok`, so `forge recommend` could print a plain `qualifies` for discover from two fixtures, which reads like the 30-case verdicts for heal and generate.

**Learnings.**
- **A missing floor must be visible.** With only two fixtures, a floor of 30 would hold discovery at "insufficient evidence" for months, so no floor is the honest choice. The verdict now says `(discovery_coverage evidence unchecked, n=2)` so nobody reads it as a 30-case result.
- **"Unchecked" does not block.** It is shown, not counted against the model. A metric that does have a floor still says "insufficient evidence" below it.

---

## 2026-12-07: A recommendation is a verdict, and thin evidence is not a pass

**What changed.** `forge run --repeat k` stores a trial index and resumes at the stored repeat count. `forge recommend` is the stage verdict. DeepEval and Promptfoo reasons carry the Wilson interval, pass^k and p95 for one metric; an assertion there can pass while `forge recommend` rejects the model on another bar, such as pass^5 or latency. Crashes are `error_rate` and no longer move the false-heal rate.

**Learnings.**
- **The first live run cannot be turned into a recommendation.** 3 bug cases and 3 cosmetic cases per model, one trial, is below the floor. The honest output is `insufficient evidence (n=3 < 30)`, not "0 false heals, so it qualifies".
- **pass^5 is a different question from the average.** A single lucky trial can clear the rate bar and still fail pass^5. Qualifying therefore requires `--repeat 5`.
- **What still has to happen on the Mac, in order.** Land the Argus fixes (P3-4), register the runner (P0-5), re-run the anchors on the patched pin (P3-8), then `forge run targets/argus --models <candidates> --repeat 5` and `forge recommend targets/argus`. Until shop-lite, loan-form and admin-table reach 30 + 30 distinct heal cases, the verdict stays "insufficient evidence" even if every planted bug is caught.
- **A leftover partial case is not the repeat count.** After 30 cases finish all 5 trials, one extra spec with a single trial no longer makes the verdict say "need 5 repeats". Below the floor, or on discovery (no floor), one unfinished fixture still blocks the verdict.
- **An empty generation stays in the score.** `specs=[]` is one failed case for that fixture. A header that omits `count` is still counted through its spec rows.
- **Promptfoo stores one directory per model and repeat** (`ollama_qwen2.5_3b-r5`). A repeat-5 config does not resume a leftover repeat-1 directory. DeepEval reads the same latest generation-call seconds as `forge recommend`, so an 800s generation fails the 600s budget in both places.
- **An empty generation is finished evidence.** One trial that returns no specs disqualifies generate, even when the other fixture has 30 complete cases. A partial extra spec still does not reset the repeat count.
- **Resume finishes the same collection.** A different pin, seed, or fixture hash is refused, including a change from a pin to no pin. The generation header stores the specs and the fixture URL the runner used. Resume rewrites only a `goto` target or `start_url` on that exact origin, so a longer port is left alone. A header with specs but no fixture URL and no discovery address is refused before the bridge starts. Promptfoo cells stay per-fixture metric checks; `forge recommend` is still the stage verdict.

**2026-12-07, Claude review check:** the action fails on Cursor Cloud Agent PRs unless `allowed_bots` includes `cursor`, and it also fails when `ANTHROPIC_API_KEY` is empty. The workflow now allows that bot and skips cleanly when the secret is missing, so the only red check on the recommendation PR is no longer a false failure.
## 2026-12-07: Split "you" vs "agent" so the board stays actionable

**What changed.** [progress.md](progress.md) and [roadmap.md](roadmap.md) now lead with an ownership split: Abhishek's blockers (Argus upstream, Mac runner, branch protection, Anthropic secret, TCS) vs the agent queue that can move without him (rigor, fixtures, hardening).

**Learnings.**
- Asking "what's pending from my end?" is the right question: M1 is blocked on two human steps, but most of M2's *code* is not. Agents should keep shipping P3b and P2 while those wait.
- Docs drift: after PRs #10–#11, progress still said "this branch is P1-2". Done-log and milestone rows need the PR number once merged, never "this PR".

**2026-12-03, PR review:** we chose Claude Code Action over PR-Agent because the repo depends on Playwright (`executor.py`, `browser` extra), so its review can judge Playwright test quality, and PR-Agent would need a separate OpenAI key.

## 2026-12-10: Two aggregate modules landed in parallel

**What happened.** PR #13 (qualify verdict) and PR #14 (eval-harness v2) each added `src/forge/aggregate.py` with a different `MetricAggregate`. PR #13's version drives `forge recommend` and both integrations, so it keeps the name; PR #14's proposed-rules module moved to `forge.aggregate_v2` with its tests.

**Learnings.**
- Two agents on one roadmap task ID (P3b-2) produce add/add conflicts that git cannot merge. Claim a task in progress.md before starting.
- Reconciling the two (one `MetricAggregate`, decisions D1, D2, D4 against the 7 Dec decisions) is a design step, not a merge step. It belongs in the P1-3 review.

## 2026-12-09: Gap analysis of the harness

Full list: [design/gap-analysis-2026-12-09.md](design/gap-analysis-2026-12-09.md). Design: [design/eval-harness.md](design/eval-harness.md) v2.

**Learnings.**
1. **The weak spots were edge cases, not missing modules.** Collector, store, metrics and integrations all existed. What would mislead a reader: rates that return 0% when there is no data (llama3.2:3b's "0% valid specs" from writing zero specs), and crashed bug cases counted as caught, which flatters the false-heal rate.
2. **Two code paths computed the "same" metric differently** (per-fixture mean vs pooled). They only agreed because heal ran on one fixture. Writing every formula in one design doc exposed it.
3. **The generate call's usage and errors lived on a header row no integration reads.** A crashed generate call would vanish. Call-level aggregates now read raw rows.
4. **Repeats need the trial in every key.** `latest_rows` would have collapsed k trials into one; fixed before `--repeat` lands.

**Effect.** New `forge.aggregate` (now `forge.aggregate_v2`, after the PR #13 merge) applies the proposed rules without changing any existing score; decisions D1 to D5 are logged as proposed for the P1-3 review.

## 2026-12-01: Count cases per model, and write tasks an agent can finish

**What changed.** The roadmap now has a task ID, files, acceptance criteria and tests for every build step, a metric rationale section, a dependency graph and an optional phase for heavier models on rented or hosted compute ([roadmap.md](roadmap.md)). [progress.md](progress.md) tracks the same IDs.

**Learnings.**
- **Our evidence was thinner than we said.** The first run's "12 heal cases" was pooled over 2 models and both kinds. Per model it was 3 bug cases and 3 cosmetic cases. With 0 false heals in 3 bug cases, the 95% Wilson upper bound on the true false-heal rate is 56%, not 24%. Always count cases per model and per kind.
- **Repeats are not cases.** k repeats measure reliability (pass^k); they don't shrink the confidence interval on a rate, because the same case run 5 times is not 5 independent cases. Seeds change the surface but keep the same planted bug, so we don't count them as new cases either (proposed in [decisions.md](decisions.md)). Reaching 30 + 30 distinct cases needs about 3 fixture apps: shop-lite (12 + 12), loan-form (12 + 12) and admin-table (6 + 6).
- **The critical path runs through two manual steps.** Landing the Argus fixes upstream and registering the Mac runner block M1. Everything else can be built in parallel by an agent against the fake bridge.
- **Docs drift fast.** The old roadmap still said "Argus SHA TBD" although `target.yaml` already pinned `03427e2`, and several done items pointed to "This PR". Task IDs that appear in both the roadmap and the tracker make drift easier to spot.
- **Per-tier policies need a code change.** `Target.models_env` puts one model in every Argus slot, so router and per-tier experiments need P3-6 first.

## 2026-11-30: Stacked PRs merge into their base, not main

Merging PRs #2, #4 and #5 put their work into the branch each one was stacked on, not into `main`. A follow-up PR brought it all in. **Learning:** open PRs against `main` by default. If you do stack them, retarget each PR to `main` as soon as the one below it merges.

## 2026-11-30: Score the tail, and prove the numbers can be trusted

**What changed.** We wrote down how we pick models, why each metric is credible and how we score the tail ([evaluation-rigor.md](design/evaluation-rigor.md)). We added `forge.stats` (Wilson intervals, pass^k, p95) and an honest self-assessment: **4.6/10** ([self-assessment](assessments/slm-forge-self-assessment.md)).

**Learnings.**
- **Our first-run numbers can't rank models.** 0 false heals in 12 cases still allows a true false-heal rate above 20% at 95% confidence. Report bug findings now and rankings later.
- **Averages hide what breaks CI.** A model that false-heals 1 run in 20 hides a real bug about monthly in a daily pipeline. pass^k (success in all k repeats), any-false-heal-over-k and p95 latency are the measures that matter.
- **Planted bugs are mutants.** The false-heal rate is mutation testing applied to a self-healing engine. That framing makes the metric easy to explain to QA leads and gives a recipe for more bug kinds.
- **Picking models ad hoc is a pitfall.** Two models that happened to fit 8 GB is not a fair test of small models. A written candidate set (Qwen3, Gemma 3, Phi-4-mini, a coder model, a 1.7B floor, plus anchors) is chosen by criteria, and leaderboards only shortlist.
- **The answer may be a policy, not a model.** Argus has three tiers, so a cascade (small model first, escalate on a failed cheap check) can be scored by escalation rate and cost per success.
- **Public fixtures will leak into training data.** Seeded fixture surfaces and held-out seeds keep scores honest once the repo is public.

## 2026-11-30: Be a plug-in, not another eval framework

**Decision.** SLM Forge becomes a plug-in for DeepEval (primary) and Promptfoo (model matrix), and reuses RAGAS for document faithfulness. Our own report engine is frozen and will be removed once the integrations match its numbers ([framework-integrations.md](design/framework-integrations.md)).

**Direction made explicit.** SLM Forge tests **the AI inside a product, not the product**. Its question is "is this model good enough for this step of an agent's job?", scored by product outcomes. The fixture apps are the exam paper, and Argus is the first agent under test.

**Learnings.**
- **We were rebuilding commodity parts.** Runners, thresholds, CI gating, dashboards and model matrices already exist. Our value is the exam paper (fixtures with planted breaks), the bridges and the outcome metrics.
- **A shared scored case keeps frameworks honest.** Both integrations read the same `EvalCase` scores, and a parity test proves they equal the old scoring. A number never changes because of which tool shows it.
- **No judge means fully local.** Our metrics read stored outcomes, so DeepEval never calls a model, and telemetry can be switched off.

**How it scales.** More agents (targets), more exam papers (fixtures) and more framework integrations. Not a bigger UI.

## 2026-11-30: Argus fixes go upstream

**What we did.** We wrote fixes for the two Argus bugs that the first live run found. They are on the `fix/small-model-robustness` branch of Skopaq-AI/skopaq, with patches in the project files under `argus-fixes/`. All 208 Argus tests pass, and the new tests fail without the fix.
- `url_matches` is now evaluated (as a substring match, the same way every Argus exporter already handles it). The prompt examples use `url_contains`. An unknown assertion type now **fails** instead of passing.
- The healer coerces model output: unknown enum values map to `unknown`/`none`, confidence is clamped to [0, 1] (anything unparseable counts as 0), values are cast to strings, and a non-object diagnosis gives no heal. `update_assertion` and `update_test_data` no longer report a heal when nothing matched.

**Learning.** An eval harness pays for itself fastest by finding bugs in the app under test, not by ranking models. Two of the three things blocking small models were Argus bugs, not model limits.

**Still open.** Argus still applies `update_assertion` heals with no guard (see the entry below). Fixing that changes product behaviour, so it is proposed rather than coded.

## 2026-11-30: Stay with small models only

**Decision.** We test small models only (about 4B parameters or fewer) on the 8 GB Mac Mini. No 7B/8B comparison.

**Why.**
- 8 GB of RAM (with a 4 GB Docker VM for Argus) only fits 3B-class models alongside Argus.
- The question that matters for Skopaq is "what can a small local model do once Argus is robust to it", and that's answerable on this hardware.
- It keeps the token budget near zero: the first live run cost $0.

**Effect.** Argus candidates are now `ollama/qwen2.5:3b` and `ollama/llama3.2:3b`. The roadmap adds a re-run on the patched Argus before any wider comparison.

## 2026-11-30: First live run (Mac Mini M1, 8 GB, 3B models)

Full results: `docs/results/2026-11-30-first-live-run.md` (PR #3).

| Model | Discover (shop-lite) | Generate | Heal |
| --- | --- | --- | --- |
| qwen2.5:3b | fail (recall 50%) | fail (0% valid specs) | fail (0% healed) |
| llama3.2:3b | pass (recall 100%) | fail (0 specs) | fail (0% healed) |

**Zero false heals.** Every planted real bug ended as a failing test, but only because nothing healed at all.

**Learnings.**
1. **Prompt examples get copied verbatim by small models.** Argus's planner prompt used `url_matches` as its example assertion, and qwen copied it into all 13 specs. Argus can't run `url_matches`, so it logged a warning and passed: those tests checked nothing. Forge was right to reject them.
2. **Model output must be treated as untrusted input.** Argus's healer passed raw model values into `FailureType()`/`FixType()`. 3B models returned `2`, `0.7`, `"update_assertation"`, which crashed 10 of 12 heal cases.
3. **The bridge must survive the app crashing.** A crash inside Argus's healer used to lose the whole case. The bridge now records it as a failed attempt (`healer_error`) and keeps the test's real status.
4. **Discovery without login sees one page.** On shop-lite, the crawler only reached the sign-in page. A target needs a way to provide credentials or a logged-in start URL.
5. **llama3.2:3b's planner produced 0 specs** on both fixtures. That's a model limit worth re-checking after the prompt fix.
6. **Forge gap:** its list of known assertions lacks `title_contains`, which Argus supports. Left alone so scoring stayed identical across models; fix in a logged decision.
7. **Ops:** the Argus container is `skopaq-skopaq-1` under docker compose, not `skopaq`. A blanket `results/` in `.gitignore` also hid `docs/results/`.

**Timings.** Building the Argus image took 5 min. shop-lite took 7m42s for all stages and both models; todomvc took 3m56s for discover and generate.

## 2026-11-30: Tether QVAC SDK as an optional runtime

Full assessment: [assessments/qvac.md](assessments/qvac.md).

**Learnings.**
- The warm path is fast (65 to 67 tok/s on an M1) and `json_schema` output is reliable, which suits field scoring.
- The cold start is the problem: 129 s cold load, and a silent 12-minute P2P registry timeout unless `fallbackSrc` is set.
- 1.4 to 1.9 GB installs, a zod advisory, and an unstable 0.x API mean we pin the exact version and pre-warm the cache.

**Effect.** QVAC is an optional runner beside Ollama (roadmap Phase 6b), behind a runtime plug-in interface ([design/runners.md](design/runners.md)).

## 2026-11-30: Argus healer can turn a real bug into a pass

**Finding.** In an integration test against real Argus code (canned LLM), an `update_assertion` fix "healed" the planted wrong cart total (₹1,198 → ₹1,098). Argus applies assertion heals with no guard, so a real regression becomes a passing test.

**Learning.** This is why the **false-heal rate** is the headline metric. A self-healing engine that heals real bugs is worse than one that doesn't heal at all.

**Proposed for Argus (not yet coded):** never auto-apply `update_assertion` on a value the test was written to check. Mark it "needs review" instead, or allow it only behind an explicit setting.

## 2026-11-30: Stage isolation and deterministic scoring

- **Heal is scored with hand-written reference specs,** not each model's own specs. A weak generator must not hide a strong healer.
- **Fixtures come with variants.** Cosmetic changes (renamed IDs) should heal. Real bugs (wrong total, broken checkout, failed payment) must stay failing.
- **Flow matching uses keyword sets** in the answer key, so it needs no judge model for v1. Revisit with 20 hand labels if it proves too strict.
- **Every row records** model, prompt/target version, fixture hash, seed, machine and time, so a run can be reproduced and resumed.

## 2026-11-30: Argus first, BFSI second

**Decision.** The first target is Argus, the Skopaq self-healing E2E engine. The BFSI document pack comes second, only if tokens allow.

**Why.** Testing our own app is a real use case with a real user, and it needs no bank or client data. Argus's LiteLLM model tiers make swapping in local models straightforward.

## 2026-11-30: Generic core with plug-ins

**Decision.** `src/forge/` never names an app or domain (a test enforces it). Apps plug in as `targets/<app>/` and document domains plug in as `domains/<pack>/`.

**Why.** Limiting it to banking made no sense for an open-source tool. Generic eval engines already exist (Promptfoo, DeepEval, RAGAS); what they lack is domain-specific traps, known-answer fixtures and audit-ready reports. That is SLM Forge's edge.

## 2026-11-30: Review of the original brief

What changed from the first plan, and why:
- **Judge model trust.** The first plan scored faithfulness with RAGAS using a local judge model. A small local judge may score generously and can share the tested model's blind spots. We keep a judge-agreement check on 20 hand labels before any judge score is reported. For Argus we avoid a judge entirely, because answers are known.
- **Golden-set effort and bias.** Drafting references with a strong model and then grading against them is grading our own homework. The golden set now mixes in real public documents (at least 15 of 50), and model-drafted references are tracked as a bias. Building it is the biggest time cost of the BFSI pack.
- **Fields scored from JSON, not regex.** Regex over free text gives false failures and is hard to audit. Models return critical fields as JSON beside the summary.
- **CI on a self-hosted Mac Mini.** Hosted macOS runners can't practically run Ollama, so model runs go to a self-hosted runner labelled `ollama`. Hosted Linux CI runs lint, types and tests only.
- **Scope cuts.** The consistency metric and `forge compare` moved to Later to protect the first report.
- **Open source vs private** became a Phase 0 decision, after a TCS contract check. Public or synthetic data only, never TCS or client data.
