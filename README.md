# SLM Forge

Local-first evaluation harness for small language models. It answers one question with evidence: **is this local model good enough for this task?**

SLM Forge has two kinds of plug-in:

- **App targets** (`targets/<app>/`): evaluate an AI app stage by stage on fixture apps with known answers. First target: **Argus**, the Skopaq self-healing E2E test engine.
- **Domain packs** (`domains/<pack>/`): evaluate document summarisation and field extraction for one domain. BFSI is planned as the first pack, after Argus.

Status: Phase 0 (scaffold). See `docs/build-plan.md`.

## Quick start

```bash
uv sync
uv run forge --help
uv run forge target validate targets/argus/target.yaml
uv run pytest
```

## Rules

- Public or synthetic data only. Never TCS or client data.
- Every result stores model tag, prompt version, target or pack version, dataset hash, seed, machine and timestamp.
- Licence: to be decided in Phase 0 (open-source core under Apache-2.0 is recommended).
