# SLM Forge

Local-first evaluation harness for **small language models**.

SLM Forge tests **the AI inside a product, not the product**. It answers one question with evidence: **is this small local model good enough for this step of an AI agent's job?** Scores come from product outcomes (did the generated test run, did it catch the planted bug, did a heal hide a real bug), not from how the text reads.

It plugs into frameworks you may already use: **DeepEval** metrics, a **Promptfoo** provider and assertions, and RAGAS for document packs. See [framework integrations](docs/design/framework-integrations.md), [evaluation rigor](docs/design/evaluation-rigor.md), [progress](docs/progress.md), and an [honest self-assessment](docs/assessments/slm-forge-self-assessment.md) (4.6/10 today).

## Plug-ins

| Kind | Where | Purpose |
| --- | --- | --- |
| **App targets** | `targets/<app>/` | Score an AI app stage by stage on fixture apps with known answers. First target: **Argus** ([Skopaq](https://github.com/Skopaq-AI/skopaq) self-healing E2E engine). |
| **Domain packs** | `domains/<pack>/` | Document summarisation and field extraction. BFSI is planned after Argus (Ollama, optionally [QVAC](docs/assessments/qvac.md)). |

The core under `src/forge/` stays generic: it never names a specific app or domain.

**Status:** Phases 0–4 built. First live run (3B models on an 8 GB Mac Mini) found two Argus bugs (fixed upstream). We evaluate **small models only** (≤4B). Details: [roadmap](docs/roadmap.md), [learnings](docs/learnings.md), [first live results](docs/results/2026-11-30-first-live-run.md).

## What it measures for Argus

| Stage | Metrics |
| --- | --- |
| Discover | flow recall, critical flow recall, flow precision |
| Generate | valid spec rate, healthy pass rate, flow coverage |
| Heal | heal success rate, **false-heal rate** (a real bug “healed” into a passing test), correct-fail rate |

Example report layout (synthetic data): [docs/examples/demo-report.md](docs/examples/demo-report.md).

## Requirements

- Python **3.11+**
- [uv](https://docs.astral.sh/uv/)
- Chromium via Playwright for fixture self-tests (`uv run playwright install chromium`)
- Optional: Ollama + a pinned Argus checkout for live model runs (Mac Mini / self-hosted; not required for unit CI)

## Quick start

```bash
uv sync --extra browser --extra deepeval
uv run forge target validate targets/argus
uv run ruff check . && uv run ruff format --check .
uv run mypy src
uv run pytest --cov=forge --cov-fail-under=80
uv run playwright install chromium
uv run forge fixture selftest targets/argus/fixtures/shop-lite
```

That matches what hosted CI enforces before merge.

## Continuous integration

Workflow: [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

| Job | Runs on | Checks |
| --- | --- | --- |
| `lint` | Ubuntu | `ruff check`, `ruff format --check` |
| `typecheck` | Ubuntu | `mypy src` (strict; browser + deepeval extras for stubs) |
| `unit` | Ubuntu | `pytest` with **≥80%** coverage on **Python 3.11 and 3.12** |
| `target validate` | Ubuntu | `forge --help`, `forge target validate targets/argus` |
| `fixture selftest` | Ubuntu | Playwright Chromium + `forge fixture selftest` (shop-lite: healthy specs pass; planted variants fail as labelled) |
| `ollama smoke` | Self-hosted Mac (`ollama` labels) | Only when repo variable `MAC_RUNNER=on`; confirms Ollama is up |

**Model evaluation does not run on hosted GitHub runners.** Live Argus × Ollama runs stay on the self-hosted Mac Mini so CI stays fast, cheap, and free of GPU/Ollama dependencies.

## Score a run in DeepEval or Promptfoo

After `forge run` has written `results/<run_id>/`:

```bash
uv sync --extra browser --extra deepeval
# DeepEval: one case per discovery, generated spec, and heal attempt
FORGE_RUN=results/<run_id> DEEPEVAL_TELEMETRY_OPT_OUT=YES \
  uv run deepeval test run targets/argus/evals/test_deepeval.py
# Promptfoo: one column per model, one row per fixture × stage
PROMPTFOO_PYTHON=.venv/bin/python PROMPTFOO_DISABLE_TELEMETRY=1 \
  npx promptfoo@0.126.0 eval -c targets/argus/evals/promptfooconfig.yaml -j 1
```

## Live run against Argus (self-hosted)

1. Check out Argus at the commit pinned in `targets/argus/target.yaml` and start it: `docker compose up -d`. The bridge expects the compose service/container naming used in that pin.
2. Run Ollama on the host and pull the small candidates: `ollama pull qwen2.5:3b && ollama pull llama3.2:3b`. The bridge reaches Ollama at `http://host.docker.internal:11434` (override with `FORGE_OLLAMA_BASE`).
3. From the repo root:

```bash
uv run forge run targets/argus --models ollama/qwen2.5:3b,ollama/llama3.2:3b --fixtures shop-lite
uv run forge report targets/argus   # writes results/<run_id>/report.md
```

`forge run` copies `targets/argus/bridge.py` into the container, serves each fixture (healthy, then every planted variant), and calls the bridge per stage. Runs are resumable (`--resume <run_id>`), repeatable (`--repeat 5` for pass^5), and stop at the target’s `budget_usd`.

Recommend a model for a stage from a stored run (no model calls):

```bash
uv run forge recommend targets/argus --run <run_id>
```

Each line is `qualifies`, `does not qualify: ...`, or `insufficient evidence`. Qualifying needs pass^5 at the stage bar, no false heal in any repeat, the worst fixture within 0.15 of the mean, and p95 inside the stage time budget. Generate and both heal metrics also need 30 distinct cases; discovery has no case floor, so its line says `discovery_coverage evidence unchecked, n=N` beside the verdict. The fixtures on `main` are 3 cosmetic and 3 bug cases, so heal and generate stay insufficient evidence until those apps grow and a Mac run uses `--repeat 5`.

Bridge integration test (real Argus checkout, canned LLM, real browser):

```bash
ARGUS_DIR=~/src/skopaq ARGUS_PYTHON=~/src/skopaq/.venv/bin/python uv run pytest -m integration
```

## Scope and limits

- **Public or synthetic data only.** No client data, no real PII.
- Headline Argus metric is the **false-heal rate**: a planted real bug must stay a failing test.
- Rankings need enough cases and repeats (see [evaluation rigor](docs/design/evaluation-rigor.md)); thin runs report findings, not league tables.
- Licence: Apache-2.0 recommended; final licence and `NOTICE` / third-party model licences land with the open-source checklist in [docs/roadmap.md](docs/roadmap.md).

## Docs

| Doc | Contents |
| --- | --- |
| [docs/roadmap.md](docs/roadmap.md) | Phases, gates, open-source checklist |
| [docs/progress.md](docs/progress.md) | Live status |
| [docs/learnings.md](docs/learnings.md) | Why the plan changed |
| [docs/decisions.md](docs/decisions.md) | Decision log |
| [docs/design/](docs/design/) | Harness, integrations, rigor |
| [CLAUDE.md](CLAUDE.md) | Agent / contributor working rules |
