# SLM Forge

Local-first evaluation harness for small language models. It answers one question with evidence: **can this local model do this job well enough?**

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

## Quick start

```bash
uv sync --extra browser
uv run forge target validate targets/argus
uv run pytest                                   # unit + end-to-end with the fake bridge
FORGE_CHROMIUM=/path/to/chrome uv run forge fixture selftest targets/argus/fixtures/shop-lite
```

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
