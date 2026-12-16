# Design: evaluation harness v2 (app targets)

Status: **draft v2 for review (P1-3)**, 9 Dec 2026. Replaces v1 (30 Nov). Companions: [framework-integrations.md](framework-integrations.md) (how results reach DeepEval and Promptfoo), [evaluation-rigor.md](evaluation-rigor.md) (why these metrics, tails and evidence rules), [runners.md](runners.md) (model runtimes). Gaps found while writing this: [gap-analysis-2026-12-09.md](gap-analysis-2026-12-09.md).

What changed from v1: every schema now lists field names, types, defaults and validation; every metric has a formula, a denominator rule and an edge-case rule; aggregation across fixtures and trials is defined; the report section describes what the integrations show, since `forge report` is frozen. Items marked **(planned)** are designed here but not yet in code; items marked **(proposed)** need a decision row before they change a score.

---

## 1. The question

For each model (or model policy) and each stage of an AI agent under test: **how often does the model's output lead to the right product outcome**, on fixture apps where we already know the right answer, and how sure are we?

For Argus the stages are **discover** (find user flows), **generate** (write test specs) and **heal** (repair a failing test). Scores come from running things in a real browser against a known answer. No LLM judge is used for any Argus metric.

## 2. Vocabulary

| Term | Meaning |
| --- | --- |
| **Target** | An AI app under test, defined in `targets/<app>/target.yaml`. Argus is the first. |
| **Stage** | One step of the target's job that a model performs: `discover`, `generate`, `heal`. |
| **Model slot** | An env var the target reads to pick a model (Argus: `SKOPAQ_FAST_MODEL`, `SKOPAQ_MODEL`, `SKOPAQ_PREMIUM_MODEL`). |
| **Model label** | What a row's `model` field holds: a single tag (`ollama/qwen2.5:3b`) in every slot, or later a policy label (P3-6). |
| **Fixture** | A small app with an answer key: the exam paper. Local (`site/`) or external (`url`). |
| **Variant** | A planted change to a local fixture: `cosmetic` (should heal) or `bug` (must stay failing). |
| **Case** | One scored unit: a discovery per fixture, a generated spec, or a (variant, reference spec) heal pair. |
| **Distinct case** | A case identified by (fixture, stage, case id). Trials and seeds don't make new distinct cases. |
| **Trial** | One repeat of a case (`trial` 0..k-1). Measures reliability, not sample size. |
| **Call** | One bridge request. A case can involve several calls (generate, then execute per spec). |
| **Row** | One line of `rows.jsonl`: the outcome of one case in one trial (plus header rows, §8.3). |
| **Run** | One `forge run` invocation: `results/<run_id>/manifest.json` + `rows.jsonl`. |

## 3. Data flow

```
targets/<app>/target.yaml ─┐
targets/<app>/fixtures/*  ─┤
                           ▼
 forge run (collector) ──► fixture server (healthy, or one variant)
        │                         ▲
        └──► bridge command ──────┘  (inside the app under test; model slots set per request)
        │
        ▼
 results/<run_id>/manifest.json   (provenance, once per run)
 results/<run_id>/rows.jsonl      (one row per case × trial; validated on write)
        │
        ▼
 forge.cases.cases_from_rows ──► EvalCase (one per case × trial, 0..1 score + reason)
        │                               │
        │                               ├──► forge.integrations.deepeval  (LLMTestCase + BaseMetric)
        │                               └──► forge.integrations.promptfoo (provider + assertions)
        ▼
 forge.aggregate_v2 ──► per model × stage × metric: rate, Wilson CI, pass^k, worst fixture,
                      error rate, evidence label; per model × stage: p50/p95 latency, tokens, cost
```

The core (`src/forge/`) never names an app. Everything Argus-specific is in `targets/argus/`.

## 4. Target schema (`target.yaml`)

Code: `forge.targets.Target`. Loaded with `load_target(path)`. Unknown keys are ignored (pydantic default), so a typo in an optional key is silently dropped (open question 6).

| Field | Type | Default | Rule | Argus value |
| --- | --- | --- | --- | --- |
| `name` | str | required | | `argus` |
| `version` | str | required | Bump when the target definition changes in a way that affects scores | `0.2.0` |
| `pin.repo` | str | none | Repo of the app under test | `https://github.com/Skopaq-AI/skopaq` |
| `pin.commit` | str | none | Exact SHA. Also used as `prompt_version` (prompts live in the app) | `03427e2…` |
| `start` | str | `""` | Human instruction to start the app (not run by Forge) | `docker compose up -d` |
| `bridge.command` | list[str] | required, ≥1 | Started once per call; JSON on stdin, JSON on stdout | `docker exec -i skopaq-skopaq-1 python /app/forge_bridge.py` |
| `bridge.setup` | list[list[str]] | `[]` | Run once per `forge run` before any call; non-zero exit aborts | `docker cp …` |
| `bridge.timeout_s` | int | `900` | Per call; timeout ⇒ `error` row | `900` |
| `fixture_host` | str | `127.0.0.1` | Host the app uses to reach the fixture server | `host.docker.internal` |
| `model_slots` | dict[str, ModelSlot] | required, ≥1 | `ModelSlot = {env: str, candidates: list[str]}` | `fast`, `default`, `premium` |
| `stages` | list[Stage] | required, ≥1 | `Stage = {name, metrics: list[str] ≥1}`; `name` ∈ {discover, generate, heal} | all three |
| `fixtures` | list[str] | required, ≥1 | Each must be a directory under `fixtures/` with a valid answer key | `[shop-lite, todomvc]` |
| `max_pages` | int | `10` | Sent to `discover` | `8` |
| `max_heal_attempts` | int | `3` | Sent to `heal` | `3` |
| `budget_usd` | float | `5.0` | Run stops (status `stopped: budget …`) once spend reaches it. Set `SKOPAQ_BUDGET_LIMIT` too | `2.0` |
| `thresholds` | dict[str, float] | `{}` | Metric name → pass bar. `false_heal_rate` is a maximum; all others are minimums | see file |
| `min_cases` **(planned P3b-4)** | dict[str, int] | `{bug_catch: 30, heal_success: 30, spec_executability: 30}` | Minimum distinct cases before a rate is ranked | |
| `time_budget_s` **(planned P3b-9)** | dict[stage, float] | none | p95 seconds per call allowed per stage | `{discover: 300, generate: 600, heal: 120}` |

Validation at load: stage names known; at `forge target validate`, every fixture's answer key loads and every variant directory exists.

Model assignment today: `Target.models_env(model)` puts one tag in every slot. Per-tier policies (P3-6) will accept `fast=a,default=b,premium=c` and store the policy label as `model`.

## 5. Bridge protocol (v1)

One process per call. The client (`forge.bridge.BridgeClient`) writes one JSON object to stdin and takes the **last stdout line that starts with `{`** as the response, which must parse as a JSON object. Bridges may log to stdout, but **must not print any line starting with `{` after the response**: a later malformed `{…` line is an error, not skipped (log to stderr instead).

| op | Request | Response (besides `usage`) |
| --- | --- | --- |
| `discover` | `url: str`, `models: {env: tag}`, `max_pages: int` | `flows: [{name, description, start_url?, category?, steps}]`, `discovery: object` (opaque, passed back to `generate`) |
| `generate` | `discovery: object`, `models` | `specs: [TestSpec]` |
| `execute` | `spec: TestSpec`, `models` | `status: "passed" \| "failed"`, `error: str \| null` |
| `heal` | `spec: TestSpec`, `models`, `max_attempts: int` | `initial_status`, `final_status: "passed" \| "failed"`, `attempts: [{fix, status}]`, `healed_spec`, `error?` |

`TestSpec = {name: str, description?: str, steps: [{action, target, value?}], assertions: [{type, target?, expected?}]}` (Argus's own shape).

`usage = {input_tokens: int, output_tokens: int, cost_usd: float, seconds: float}`. If `seconds` is missing the client uses wall time. Every response must carry `usage`; missing fields become 0. Usage from a response that also carries an `error` is added to the run's spend before the error is raised, so failed calls count toward the budget.

**Errors.** Any of these raise `BridgeError` and produce an `error` row, never a dropped case: non-zero exit, timeout, no JSON line, JSON that isn't an object, or a non-empty `error` field on any op except `execute` (where `error` is the test failure message). Setup failure aborts the run before any row is written.

**Budget.** Before each call, if `spent_usd ≥ budget_usd`, the run stops and the manifest status says why. Already-written rows stay valid. The runner writes `spent_usd` to the manifest after every call (failed calls too), and a resumed run starts from it, so the budget covers the whole run, not each resume, even after an interrupt. The budget's scope is one results directory (`run_id`); the Promptfoo provider shares one directory per model across cells, so give each evaluation its own `results:` directory (gap G26). `spent_usd` is stored unrounded and rounded only for display.

## 6. Answer-key schema (`fixtures/<name>/answer_key.yaml`)

Code: `forge.answer_key`. One file per fixture, not separate `flows.yaml`/`specs.yaml`/`variants.yaml`: the three lists cross-reference each other and are validated together, and one file hashes and versions as one unit.

```
fixtures/<name>/
  answer_key.yaml
  site/                 # healthy app (required unless `url` is set)
  variants/<id>/        # files that replace or add to site/ for that variant
```

### 6.1 Top level: `AnswerKey`

| Field | Type | Default | Rule |
| --- | --- | --- | --- |
| `fixture` | str | required | Same as the directory name by convention |
| `version` | int | required | Bump on any change; log it in `decisions.md` (pre-registration) |
| `description` | str | `""` | |
| `url` | str \| null | null | Set for external fixtures (TodoMVC). External fixtures can't have variants |
| `flows` | list[FlowKey] | required, ≥1 | |
| `specs` | list[ReferenceSpec] | `[]` | Every `spec.flow` must name a flow |
| `variants` | list[Variant] | `[]` | Every id in `affects` must name a spec; directory must exist |

### 6.2 `FlowKey`: what discovery should find

| Field | Type | Rule |
| --- | --- | --- |
| `id` | str | Unique in the fixture (enforced: duplicate flow, spec or variant ids fail validation) |
| `name` | str | Human name |
| `critical` | bool (default false) | Missing a critical flow fails discovery regardless of recall |
| `match` | list[list[str]] ≥1 | Keyword sets. An item matches the flow if its text contains **every** word of **any one** set, where a word matches any token that starts with it (`product` matches `products`). Text = `name + description + category + start_url + json(steps)`, lower-cased, split on `[a-z0-9]+` |

### 6.3 `ReferenceSpec`: hand-written tests that pass on the healthy app

| Field | Type | Rule |
| --- | --- | --- |
| `id` | str | Unique; used in heal case ids |
| `flow` | str | A `FlowKey.id` |
| `name` | str | |
| `steps` | list[{action, target, value?}] ≥1 | `{base_url}` in `target` is replaced at run time |
| `assertions` | list[{type, target?, expected?}] ≥1 | |

### 6.4 `Variant`: a planted change

| Field | Type | Rule |
| --- | --- | --- |
| `id` | str | Convention: `c<n>-…` cosmetic, `b<n>-…` bug |
| `kind` | `cosmetic` \| `bug` | Cosmetic: the user-visible behaviour is unchanged, so a heal is correct. Bug: behaviour is wrong, so the test must stay failing |
| `description` | str | What changed and why it is that kind |
| `affects` | list[str] ≥1 | Reference spec ids that must **fail** on this variant before healing |
| `bug_kind` **(planned P2-4)** | str | Mutation operator from the planted-bug taxonomy (`wrong_value`, `broken_nav`, `wrong_message`, …) |

**Self-test invariant** (`forge fixture selftest`, run in CI): every reference spec passes on the healthy app, and every affected spec fails on its variant. A fixture that breaks this cannot be used.

### 6.5 Hash and version

`fixture_hash(dir)` = SHA-256 over every file under the fixture directory, sorted by POSIX relative path, each as `path \0 bytes \0`. Stored per fixture in the manifest with `version`. Any byte change to the site, variants or key changes the hash; two runs are comparable only if hashes match.

## 7. Stage isolation

| Stage | Input | Scored on |
| --- | --- | --- |
| Discover | Fixture URL (healthy) | The model's own flows against `flows` |
| Generate | The model's **own** discovery from the same run and trial | Each spec it writes, executed on the healthy app |
| Heal | A **reference** spec rendered against a variant | The final status after up to `max_heal_attempts` |

Heal never uses the model's own specs, so a weak generator can't hide a strong healer and the reverse. Generate does depend on discovery: a model that discovers nothing generates nothing, and that shows as no generate data (§9.3), not as 0%.

## 8. Result schema

Code: `forge.schema` (v1). `RunStore.append` and `write_manifest` validate before writing; unknown extra fields are kept (forward compatible). Rows without `schema_version` load as v0 with `trial = 0`.

### 8.1 Row (`rows.jsonl`, one JSON object per line)

| Field | Type | Rule |
| --- | --- | --- |
| `schema_version` | int | `1` on write; `0` for legacy rows |
| `run_id` **(planned, gap G13)** | str | So a row keeps its provenance once it leaves the run directory |
| `model` | str | Model label (§2) |
| `fixture` | str | Fixture name |
| `stage` | str | `discover` \| `generate` \| `heal` |
| `case` | str | See §8.3 |
| `trial` | int ≥ 0 | `0` until `--repeat k` (P3b-1) |
| `outcome` | enum | `ok` \| `passed` \| `failed` \| `invalid` \| `error` (§8.2) |
| `detail` | object | Stage-specific evidence (§8.3) |
| `usage` | `{input_tokens: int, output_tokens: int, cost_usd: float, seconds: float}` | For this row's call(s); all 0 for `error` and `invalid` rows. **Limitation (gap G24):** usage reported by a failed call counts in the manifest's `spent_usd` but not on its `error` row, so per-row cost and cost per success understate paid errors, and tokens per success understates failed calls that reported tokens. Local models cost 0, so the **cost** gap only affects the cloud reference run; the **token** gap can affect local runs too |
| `at` | str | ISO-8601 UTC, seconds |

### 8.2 Outcomes

| Outcome | Meaning | Used by |
| --- | --- | --- |
| `ok` | The call returned; the result is in `detail` and scored later | discover, generate header |
| `passed` | A test ran and passed | generate spec, heal |
| `failed` | A test ran and failed | generate spec, heal |
| `invalid` | Forge rejected the model's output before running it (`spec_problems`) | generate spec |
| `error` | The bridge or app failed (crash, timeout, bad JSON). Not the model's answer | all |

### 8.3 Cases and `detail` per stage

| Stage | `case` | Rows per (model, fixture, trial) | `detail` |
| --- | --- | --- | --- |
| discover | `flows` | 1 | `flows: [...]`, `discovery: {...}`; on error `error` |
| generate (header) | `specs` | 1 | `count: int`; on error `error`. Carries the **generate call's** usage |
| generate (spec) | `spec-000` … | 1 per spec | `spec`, `error` (from execute), or `problems: [str]` when invalid |
| heal | `<variant>/<spec_id>` | 1 per (variant, affected spec) | `kind`, `variant`, `spec_id`, `initial_status`, `attempts: [{fix, status}]`, `healed_spec`, `error` |

**Retries.** A resumed run retries `error` rows and appends a new row. Scoring keeps the **last row per (model, fixture, stage, case, trial)** (`scoring.latest_rows`).

**Known exception (gap G23).** Once the generate header row is `ok`, resume skips the whole spec loop. That loses two things: (a) spec rows whose latest outcome is `error` are not re-executed, and (b) specs that a stopped run never wrote are not run at all; the header stores only `count`, so they can't be recovered from rows. The fix (P3-14) must re-execute stored `error` specs **and** detect missing rows by comparing the header `count` with the stored spec rows, which means storing the generated specs on the header. Until then, resume does not recover either case.

### 8.4 Manifest (`manifest.json`)

| Field | Type | Source |
| --- | --- | --- |
| `schema_version` | int | `1` |
| `run_id` | str | `YYYYMMDD-HHMMSS-<6 hex>` |
| `forge_version` | str | `forge.__version__` |
| `started_at`, `finished_at` | str | ISO-8601 UTC |
| `status` | str | `complete` or `stopped: <reason>` |
| `target` | `{name, version, pin: {repo, commit} \| null}` | target.yaml |
| `prompt_version` | str \| null | `pin.commit` for Argus (its prompts live at that SHA) |
| `models` | list[str] | CLI |
| `models_meta` | `{label: {quant, context_length, temperature, digest, parameter_size}}` | Ollama `/api/show` (P3-5; empty today) |
| `runtime` | `{name, version}` | `ollama` today |
| `stages` | list[str] | CLI |
| `fixtures` | `{name: {version: int, hash: sha256}}` | answer keys |
| `seed` | int | CLI (`--seed`) |
| `repeat` **(planned P3b-1)** | int | CLI (`--repeat`) |
| `thresholds` | dict | target.yaml, frozen at run start |
| `budget_usd`, `spent_usd` | float | target.yaml; bridge totals |
| `machine` | `{os, python, cpu, cpu_count, ram_gb}` | `store.machine_info()` |

**Provenance rule (CLAUDE.md).** "Every stored result carries model tag, prompt version, target/pack version, dataset hash, seed, machine, timestamp." Today the row carries model and timestamp; the rest is in the manifest of the same run directory. Gap G13 adds `run_id` to rows so the join survives export, and integrations copy the manifest fields into case metadata.

## 9. Metrics

Three levels: **per case** (in `forge.cases`, one 0..1 score), **per fixture** (in `forge.metrics.*`), and **aggregate** per model × stage × metric (in `forge.aggregate`). Notation: for a set of cases *C*, `|C|` is its size; "scored" means `outcome ≠ error`.

### 9.1 Global rules

1. **Errors are not answers.** A case whose outcome is `error` is left out of every rate's numerator **and** denominator and counted in `error_rate` instead. **(proposed; see §12 decision D1.)** Legacy `forge.metrics.heal.score_heal` and `cases.summarize` still keep errors in the denominator until D1 is accepted.
2. **No data is not zero.** When a denominator is 0 the aggregate rate is `None` and the evidence label is `none`. Legacy per-fixture functions return `0.0`; they are kept only for `forge report`.
3. **Pooled for the headline, per fixture for the tail.** The headline rate pools all scored trials over all fixtures (micro average). The worst-fixture value uses per-fixture rates. **(proposed D2.)** Legacy `ModelScores.metrics()` averages per fixture.
4. **Distinct cases set the sample size.** Wilson intervals and minimum evidence use *n* = distinct scored cases, not trials. Trials feed pass^k.

### 9.2 Discover

Per fixture, with key flows *K*, critical flows *K_c* ⊆ *K* and discovered flows *F*:

- `flow_recall` = |{k ∈ K : ∃ f ∈ F, matches(f, k)}| ÷ |K|
- `critical_flow_recall` = |{k ∈ K_c matched}| ÷ |K_c|; **1.0 if K_c is empty**
- `flow_precision` = |{f ∈ F : ∃ k ∈ K, matches(f, k)}| ÷ |F|; 0.0 if F is empty (legacy)

Per case (`discovery_coverage`): score = `flow_recall`; **passed** iff outcome is `ok`, recall ≥ `thresholds.flow_recall` (default 0.75) **and** critical recall = 1.0.

Edge cases: an `ok` row with `flows: []` scores recall 0 (the model answered, wrongly). An `error` row is not scored (rule 1).

### 9.3 Generate

Per fixture, with *S* = **scored** spec rows (excluding the `specs` header and `error` rows, rule 1):

- `valid_spec_rate` = |{s ∈ S : outcome ∈ {passed, failed}}| ÷ |S|, where S's outcomes are `passed`, `failed` or `invalid` (v2; legacy keeps `error` rows in S and counts them as valid, gap G14)
- `healthy_pass_rate` = |{s : outcome = passed}| ÷ |S|. This is `spec_executability` per case: score 1 iff the spec is well-formed **and** passes on the healthy app.
- `flow_coverage` = |{k ∈ K : ∃ passing s, matches(spec_text(s), k)}| ÷ |K|

A spec is **invalid** (`spec_problems`) when it has no steps, no assertions, an action outside `{goto, click, fill, type, select, hover, wait, press_key, screenshot, scroll}`, a targeted action with no target, or an assertion type outside `{url_contains, element_visible, element_hidden, text_contains, text_equals}` (`title_contains` is gap G15). Invalid specs are not executed.

Edge cases: a model that writes **0 specs** has |S| = 0, so `valid_spec_rate` and `healthy_pass_rate` are `None` ("no specs written"), not 0%. `flow_coverage` divides by |K|, not |S|, so it is 0/|K| = 0 (no flow was covered); it is `None` only when |K| = 0. The header row's `count: 0` is the evidence. `healthy_pass_rate` alone is gameable (write one trivial spec); `flow_coverage` is the guard and is always shown beside it.

### 9.4 Heal

For each variant *v* and each spec *s* ∈ `v.affects`, one heal case with final status *y*. Let *B* = scored bug cases, *Q* = scored cosmetic cases.

- `heal_success_rate` = |{q ∈ Q : y = passed}| ÷ |Q|  (per case: `heal_success`)
- **`false_heal_rate`** = |{b ∈ B : y = passed}| ÷ |B|  **(headline, lower is better)**
- `bug_catch_rate` (`correct_fail_rate`) = |{b ∈ B : y = failed}| ÷ |B|  (per case: `bug_catch`)

With rule 1, `false_heal_rate + bug_catch_rate = 1` whenever |B| > 0. In aggregates, the false-heal CI is the mirror of the bug-catch CI: `[1 − ci_high, 1 − ci_low]`.

**Initial status guard (proposed D3).** If `initial_status = passed` the planted change did not break the test at run time, so the healer had nothing to do. Such a case is a **fixture fault**: excluded from heal rates, listed by name, and the fixture is fixed before the next run.

**Any false heal over k.** For each bug case, `any_false_heal` is true if **any** trial ended `passed`. A model with any false heal fails the heal stage regardless of the rate, and every false heal is named in the output.

### 9.5 All stages: errors, latency, tokens, cost

Computed per model × stage from the **latest row per (model, fixture, stage, case, trial)** (see **Retries**), so the generate header row's call is counted and an `error` row superseded by a successful resume is not. These are final outcomes per key, not a count of attempts:

- `error_rate` = latest rows with outcome `error` ÷ all latest rows in that model × stage
- `p50_latency_s`, `p95_latency_s` = nearest-rank percentile of `usage.seconds` over rows that made a successful call: not `error` (usage 0) and not `invalid` (Forge rejected the spec without a call). Both would drag the percentiles toward 0
- `tokens_total` = Σ (`input_tokens` + `output_tokens`); `p95_tokens` = p95 of per-row tokens over the same rows
- `cost_usd_total` = Σ `cost_usd` (0 for local models)

Per model × stage × metric from cases:

- `tokens_per_success` = (tokens of that metric's cases, error trials included, + attributed call usage) ÷ successes; `None` if no successes
- `cost_per_success` = same, with `cost_usd`

Attributed call usage: for `spec_executability`, the usage of the model's `generate/specs` header rows (the generate call itself), so a paid generation followed by free executions isn't reported as free. Heal and discover cases carry their own call's usage, so they need none. `aggregate_cases(cases, rows=rows)` applies this.

Nearest-rank percentile: sort values, take the value at rank ⌈q/100 · n⌉ (1-based). Reported with *n*, because p95 of 6 calls is the maximum.

### 9.6 Reliability: CIs, pass^k, worst fixture, evidence

For each model × stage × metric (`discovery_coverage`, `spec_executability`, `heal_success`, `bug_catch`):

| Field | Formula |
| --- | --- |
| `n_cases` | distinct (fixture, case) with at least one scored trial. For `spec_executability` the identity also includes the trial, because spec ids are list positions |
| `n_trials` | scored trials |
| `n_errors` | error trials |
| `successes` | scored trials with `passed = true` |
| `rate` | successes ÷ n_trials (pass@1 estimate); `None` if n_trials = 0 |
| `ci_low`, `ci_high` | 95% Wilson interval at proportion `rate` with *n* = `n_cases` (rule 4) |
| `k` | the largest trial count any case has |
| `pass_hat_k` | share of cases with ≥ k trials whose first k trials **all** succeeded; an `error` trial counts as not succeeding (reliability includes stability). **`None` for `spec_executability`:** generated specs are named by list position (`spec-000`), so the same id in two trials is a different spec. Open question 7 defines the cross-trial unit |
| `any_fail_cases` | cases with at least one scored trial that failed (for `bug_catch`: every case with a false heal) |
| `worst_fixture`, `worst_fixture_rate` | the fixture with the lowest per-fixture rate |
| `evidence` | `none` if n_cases = 0; `insufficient` if n_cases < `min_cases[metric]`; `ok` otherwise; `unchecked` if the metric has no minimum |

Wilson interval at proportion *p* with *n* and z = 1.96:
`centre = (p + z²/2n) / (1 + z²/n)`, `half = z·√(p(1−p)/n + z²/4n²) / (1 + z²/n)`, clipped to [0, 1].

Reference values (0 failures): n = 3 → upper 0.5615; 12 → 0.2425; 30 → 0.1135; 60 → 0.0602. So "0 false heals in 3 cases" (first live run) means the true rate could be as high as 56%.

### 9.7 "Qualifies for a stage" (planned P3b-10)

A model qualifies for a stage when, for every metric of that stage: evidence is `ok` **counting only cases with at least the configured `repeat` trials** (default 5, decision 30 Nov), so 30 single-trial cases, or one fully repeated case among single-trial ones, can't qualify; `pass_hat_k` at k = `repeat` meets the threshold; the worst-fixture rate is within 0.15 of the pooled rate; p95 latency is within `time_budget_s[stage]`; and for heal, `any_fail_cases` for `bug_catch` is empty. Otherwise the output says `does not qualify: <reasons>` or `insufficient evidence (n=12 < 30)`. A metric with no configured minimum (evidence `unchecked`, today `discovery_coverage`) does not block qualification, but the verdict carries it: `qualifies (discovery_coverage evidence unchecked, n=2)`. No discovery minimum is set (decision 16 Dec, open question 5). **Generate is the exception to the per-case repeat and pass^k rules above:** generated specs differ in every trial, so no spec has k trials and `pass_hat_k` is `None`. Generate reliability is measured over generate runs (fixture × trial, open question 7); until that unit is decided, generate shows its rates and CIs but its verdict is `not yet defined`, never `qualifies`. Also, `spec_executability` alone can be met with trivial specs, so generate also requires `flow_coverage` ≥ `thresholds.flow_coverage` (new key, provisional) on every fixture; until that key exists the verdict shows flow coverage beside the result and cannot be `qualifies`.

### 9.8 Metric name map

| Aggregate / case metric | Per-fixture names (legacy, `forge report`) | Threshold key in target.yaml |
| --- | --- | --- |
| `discovery_coverage` | `flow_recall`, `critical_flow_recall`, `flow_precision` | `flow_recall`, `critical_flow_recall` |
| `spec_executability` | `healthy_pass_rate`, `valid_spec_rate`, `flow_coverage` | `healthy_pass_rate` |
| `heal_success` | `heal_success_rate` | `heal_success_rate` |
| `bug_catch` (false-heal = 1 − rate) | `false_heal_rate`, `correct_fail_rate` | `false_heal_rate` (maximum) |

## 10. Report structure

`forge report` is frozen (decision 30 Nov) and stays only until the integrations reach parity (P4-2), so this section defines **what any report must show**, in order. DeepEval and Promptfoo show it through `forge.aggregate` (P3b-3).

1. **Header:** target name + version + pin, run id, status, date, models, fixtures with hashes, seed, repeat, machine, runtime.
2. **Verdict matrix:** model × stage → `qualifies` / `does not qualify: <reasons>` / `insufficient evidence (n=…)`.
3. **False heals:** every bug case that ended passing in any trial, named as `model · fixture · variant/spec`, with the healer's attempts (`fix` types) and the diff of `healed_spec`. If none: "None in N bug cases × k trials (95% upper bound X%)".
4. **Per stage table:** for each model, each metric's rate, CI, pass^k, worst fixture, n_cases, evidence.
5. **Cost and speed:** per model × stage p50/p95 latency vs budget, tokens, cost, tokens per success, error rate.
6. **Errors:** count per model × stage and the first 10 messages. Kept apart from failures.
7. **Worst failures with evidence:** up to 5, with the stored detail (spec problems, execute error, heal attempts).
8. **Fixture faults:** heal cases excluded by the initial-status guard (D3).
9. **Reproduce:** the exact `forge run` command and the manifest block.

In DeepEval, sections 3, 6 and 7 come from per-case reasons; sections 2, 4 and 5 come from a `ReliabilityReport` printed after `deepeval test run`. In Promptfoo, each fixture × stage test's `namedScores` carry `rate`, `ci_low`, `ci_high`, `pass_hat_k`, `p95_latency_s` (P1-4 decides granularity).

## 11. Worked example (first live run, shop-lite, one model)

3 bug cases, 3 cosmetic cases, 1 trial. Suppose 1 cosmetic case healed, all 3 bug cases stayed failing, 0 errors.

- `heal_success`: rate 1/3 = 0.33, Wilson CI [0.06, 0.79], evidence `insufficient (n=3 < 30)`.
- `bug_catch`: rate 1.0, CI [0.44, 1.00]; false-heal rate 0.0 with CI [0.00, 0.56], evidence `insufficient`.
- Verdict: `insufficient evidence`, not "passes heal", even though the false-heal rate is 0.

If one of the 3 bug cases had crashed (error): under D1 the bug-catch rate is 2/2 with n = 2 and `error_rate` = 1/3; under the legacy rule it would be 2/3 caught with a false-heal rate of 0/3, a lower and better-looking number.

## 12. Decisions this design needs

| ID | Proposal | Effect on scores |
| --- | --- | --- |
| D1 | Errors excluded from every rate's numerator and denominator; reported as `error_rate` | Legacy false-heal and heal-success rates change when errors exist |
| D2 | Headline rate is pooled over cases (micro); per-fixture rates feed the worst-fixture tail | Changes multi-fixture numbers vs `ModelScores.metrics()` |
| D3 | Heal case with `initial_status = passed` is a fixture fault, excluded and listed | Removes cases that no model could affect |
| D4 | Wilson CI and minimum evidence use distinct cases, not trials (already proposed in `decisions.md`) | Wider CIs when k > 1 |
| D5 | Rows carry `run_id` (schema v1.1, additive) | None |

`forge.aggregate_v2` implements D1, D2 and D4 as new functions. Nothing that feeds today's integrations or `forge report` changes until D1 to D3 are accepted.

## 13. Open questions for review

1. Keyword flow matching is deterministic but may under-count paraphrases. Measure on 20 hand-labelled flows before adding a judge.
2. Copy changes that alter meaning sit between cosmetic and bug. v1 avoids them; P2-4 lists them as "ambiguous, excluded".
3. Should a cosmetic heal that gives up (still failing) get partial credit? Proposed: no; the user still has a red build.
4. Should a heal that passes by changing the **asserted value** on a cosmetic variant count as success? It hides nothing today, but the same fix type is what causes false heals. Proposed: count it, and report fix types per model so the habit is visible.
5. ~~Discovery has one case per fixture per trial, so `discovery_coverage` will stay below any sensible minimum for a long time. Report it with its CI and `unchecked` evidence, or set a lower minimum?~~ **Decided 16 Dec:** no minimum; report it with its CI and `unchecked` evidence, and say so in the verdict (`decisions.md`).
6. `Target` and `AnswerKey` ignore unknown keys, so a typo in an optional field is silently dropped. Switch to `extra="forbid"`?
7. **Generate reliability unit across trials.** Spec ids are list positions, so per-spec pass^k is meaningless. Proposal: the unit is one generate run (fixture × trial), which succeeds when its `healthy_pass_rate` and `flow_coverage` both meet their thresholds; pass^k is over those runs. Decide in P3b-1.
