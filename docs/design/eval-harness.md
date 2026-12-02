# Design: evaluation harness v1 (app targets)

> Partly superseded (2026-11-30): the runner and report parts are replaced by framework integrations. See [framework-integrations.md](framework-integrations.md) and [evaluation-rigor.md](evaluation-rigor.md). Fixtures, bridge protocol, answer keys and metrics below still apply.

Status: draft for Phase 1 review. Schemas below are `v1`.

## Question the harness answers

For each model and each stage of an AI app under test: how often does it get the right answer, on fixtures where we already know the right answer? For Argus the stages are **discover**, **generate** and **heal**.

## Moving parts

```
forge run ──► fixture server (healthy or a planted variant)
   │
   └──► target bridge (a command from target.yaml; JSON in, JSON out)
            └── runs inside the app under test (Argus container), with model tiers set per request
   │
   ▼
results/<run_id>/manifest.json + rows.jsonl ──► forge report ──► report.md
```

The core (`src/forge/`) knows nothing about Argus. Everything app-specific lives in `targets/argus/`: the bridge script, the model-slot mapping and the fixtures.

## Bridge protocol (v1)

The runner starts the bridge command once per request, writes one JSON object to stdin and reads one JSON object from stdout. Every response carries `usage: {input_tokens, output_tokens, cost_usd, seconds}`.

| op | Request fields | Response fields |
| --- | --- | --- |
| `discover` | `url`, `models`, `max_pages` | `flows: [{name, description, start_url, steps}]` |
| `generate` | `discovery`, `models` | `specs: [TestSpec]` |
| `execute` | `spec`, `models` | `status: passed or failed`, `error` |
| `heal` | `spec`, `models`, `max_attempts` | `final_status`, `attempts: [{fix, status}]`, `healed_spec` |

`models` maps the target's env vars to model tags (e.g. `SKOPAQ_FAST_MODEL: ollama/qwen2.5:3b`). `TestSpec` is Argus's own shape: `{name, steps: [{action, target, value}], assertions: [{type, target, expected}]}`.

A bridge failure (non-zero exit, bad JSON, timeout) is recorded as an `error` row and scored as a miss, never silently dropped.

## Fixture answer key (v1)

Each fixture lives in `targets/<app>/fixtures/<name>/`:

- `site/`: the healthy app (static files).
- `variants/<id>/`: files that replace or add to `site/` for that variant.
- `answer_key.yaml`:
  - `flows`: the flows a good discovery should find. Each has `id`, `name`, `critical`, and `match`: a list of keyword sets; a discovered flow matches if its name + description + steps contain every word of any one set.
  - `specs`: hand-written reference specs that pass on the healthy app. `{base_url}` is replaced at run time.
  - `variants`: `id`, `kind` (`cosmetic` or `bug`), `description`, `affects` (reference spec ids).

The answer key is hashed (SHA-256 over the fixture directory) and the hash goes into every result row.

## Stage isolation

- **Discover** is scored on its own output.
- **Generate** is scored on the specs a model writes from its *own* discovery, executed on the healthy app.
- **Heal** is scored with the *reference* specs, not the model's own, so a weak generator doesn't hide a strong healer (or the reverse). For each variant, each affected reference spec runs against the variant; the bridge executes and heals it up to `max_attempts`.

## Metrics

| Stage | Metric | Definition |
| --- | --- | --- |
| discover | flow recall | key flows matched by at least one discovered flow ÷ key flows |
| discover | critical flow recall | same, critical flows only |
| discover | flow precision | discovered flows matching some key flow ÷ discovered flows |
| generate | valid spec rate | specs with ≥1 step, ≥1 assertion and known action/assertion types ÷ specs |
| generate | healthy pass rate | specs passing on the healthy app ÷ specs |
| generate | flow coverage | key flows matched by a *passing* spec ÷ key flows |
| heal | heal success rate | cosmetic cases ending `passed` ÷ cosmetic cases |
| heal | **false-heal rate** | bug cases ending `passed` ÷ bug cases (lower is better; the headline) |
| heal | correct-fail rate | bug cases ending `failed` ÷ bug cases |
| all | latency, tokens, cost | summed from `usage` per stage |

A model **passes** a stage when it clears the thresholds in `target.yaml` (provisional until set with real QA leads). False-heal rate has a hard ceiling: any false heal is called out by name in the report.

## Results (v1)

Defined in `src/forge/schema.py` (`ResultRow`, `RunManifest`). `RunStore.append` and `write_manifest` validate before writing. Rows from the first live run (no `schema_version`) still load as v0 with `trial=0`.

`results/<run_id>/manifest.json`: run id, started/finished, target name + version, target pin (e.g. Argus commit), models, fixtures with answer-key hashes, machine (OS, CPU, RAM), forge version, seed, plus:

| Field | Meaning |
| --- | --- |
| `schema_version` | `1` for current writes |
| `models_meta` | `{tag: {quant, context_length, temperature, digest}}` (filled by P3-5) |
| `runtime` | `{name, version}` (default `ollama`) |
| `prompt_version` | for Argus, the pinned commit SHA |
| `repeat` | number of trials per case (`forge run --repeat k`, default 1) |

`results/<run_id>/rows.jsonl`: one row per (model, fixture, stage, case, trial):

`{schema_version, model, fixture, stage, case, trial, outcome, detail, usage, at}`

`outcome` is one of `ok | passed | failed | invalid | error`. `trial` is `0 .. repeat-1`. Resume keys on the 5-tuple; v0 rows without `trial` load as trial 0.

## Report

`forge report <run_id>` writes `report.md`: headline table (model × stage pass/fail), false-heal callout, per-stage tables, the 5 worst failures with evidence, and the reproducibility block from the manifest.

## Open questions for review

1. Keyword matching for flows is deterministic but may under-count paraphrases. Alternative: a judge model with a hand-labelled agreement check (as planned for the BFSI pack). Start with keywords; measure on 20 hand-labelled flows.
2. Cosmetic copy changes (button text) sit between cosmetic and bug. v1 avoids them; revisit with QA leads.
3. Heal currently treats "healer gave up, test still fails" on a cosmetic case as a miss. Should it be partial credit?
