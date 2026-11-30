# SLM Forge

SLM Forge tests **the AI inside a product, not the product**. It answers one question with evidence: **is this small local model good enough for this step of an AI agent's job?** Scores come from product outcomes (did the generated test run, did it catch the planted bug, did a heal hide a real bug), not from how the text reads.

It is a plug-in for the eval frameworks you already use: **DeepEval** metrics, a **Promptfoo** provider and assertions, and RAGAS reused for document packs. See [framework integrations](docs/design/framework-integrations.md), [evaluation rigor](docs/design/evaluation-rigor.md), [progress](docs/progress.md) and our [honest self-assessment](docs/assessments/slm-forge-self-assessment.md) (4.6/10 today).

Two kinds of plug-in sit on a generic core:

- **App targets** (`targets/<app>/`): evaluate an AI app stage by stage on fixture apps with known answers. First target: **Argus**, the Skopaq self-healing E2E test engine.
- **Domain packs** (`domains/<pack>/`): evaluate document summarisation and field extraction for one domain. BFSI is planned after Argus, on Ollama and optionally on Tether's QVAC SDK ([assessment](docs/assessments/qvac.md)).

Status: Phases 0 to 4 built. The first live run (3B models on an 8 GB Mac Mini) found two Argus bugs, now fixed upstream. We stay with small models only. See [docs/roadmap.md](docs/roadmap.md) and the [learnings log](docs/learnings.md).

## What it measures for Argus

| Stage | Metrics |
| --- | --- |
| Discover | flow recall, critical flow recall, flow precision |
| Generate | valid spec rate, healthy pass rate, flow coverage |
| Heal | heal success rate, **false-heal rate** (a real bug "healed" into a passing test), correct-fail rate |

See [docs/examples/demo-report.md](docs/examples/demo-report.md) for the report layout (fake data).

## Score a run in DeepEval or Promptfoo

```bash
uv sync --extra browser --extra deepeval
# DeepEval: one test case per discovery, generated spec and heal attempt
FORGE_RUN=results/<run_id> DEEPEVAL_TELEMETRY_OPT_OUT=YES uv run deepeval test run targets/argus/evals/test_deepeval.py
# Promptfoo: one column per model, one row per fixture and stage (Argus and Ollama running)
PROMPTFOO_PYTHON=.venv/bin/python PROMPTFOO_DISABLE_TELEMETRY=1 \
  npx promptfoo@0.126.0 eval -c targets/argus/evals/promptfooconfig.yaml -j 1
```

## Quick start

```bash
uv sync --extra browser --extra deepeval
uv run forge target validate targets/argus
uv run pytest --cov=forge --cov-fail-under=80   # unit + end-to-end with the fake bridge
uv run playwright install chromium
uv run forge fixture selftest targets/argus/fixtures/shop-lite
```

Hosted CI runs lint, format, mypy, unit tests with coverage (Python 3.11 and 3.12), target validate, and the shop-lite fixture selftest. Model runs stay on the self-hosted Mac Mini (`ollama` runner).

## Live run against Argus (on the Mac Mini)

1. Check out Argus at the commit pinned in `targets/argus/target.yaml` and start it: `docker compose up -d`. The bridge expects the container to be named `skopaq`.
2. Make sure Ollama is running on the host and the models are pulled (`ollama pull qwen2.5:3b && ollama pull llama3.2:3b`). The bridge reaches it at `http://host.docker.internal:11434` (override with `FORGE_OLLAMA_BASE`).
3. Run from the repo root:

```bash
uv run forge run targets/argus --models ollama/qwen2.5:3b,ollama/llama3.2:3b --fixtures shop-lite
uv run forge report targets/argus            # writes results/<run_id>/report.md
```

`forge run` copies `targets/argus/bridge.py` into the container, serves each fixture (healthy, then every planted variant) and calls the bridge per stage. Runs are resumable (`--resume <run_id>`) and stop at the target's `budget_usd`.

Integration test of the bridge against a real Argus checkout (canned LLM, real browser):

```bash
ARGUS_DIR=~/src/skopaq ARGUS_PYTHON=~/src/skopaq/.venv/bin/python uv run pytest -m integration
```

## Rules

- Public or synthetic data only. Never TCS or client data.
- Every result stores model, target pin, fixture hash, machine, seed and timestamp.
- Licence: to be decided before open-sourcing (Apache-2.0 recommended). The repo is private until then.
