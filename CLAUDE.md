# SLM Forge: agent instructions

Read `docs/build-plan.md` and `docs/decisions.md` at the start of every session.

## What this is
A local-first harness that scores small local models (via Ollama / LiteLLM) on real tasks and produces an audit-ready report. Core engine is generic; domain knowledge lives in plug-ins:
- `targets/<app>/target.yaml`: an AI app under test. First target: Argus (github.com/Skopaq-AI/skopaq). We vary its LiteLLM model tiers (SKOPAQ_FAST_MODEL, SKOPAQ_MODEL, SKOPAQ_PREMIUM_MODEL) and score each stage (discover, generate, heal) on fixture apps with known answers.
- `domains/<pack>/pack.yaml`: a document domain (BFSI later).

## Rules
- `src/forge/` never names a specific app or domain. Put that in targets/ or domains/.
- Public or synthetic data only. No TCS or client data, no real PII.
- Every stored result carries: model tag, prompt version, target/pack version, dataset hash, seed, machine, timestamp.
- Headline Argus metric is the false-heal rate: a planted real bug must end as a failing test, never a "healed" pass.
- Token budget: local models for every tested slot; at most one cloud reference run per experiment; set SKOPAQ_BUDGET_LIMIT.
- Small commits, tests with every change. A score may only change when a decision is logged in docs/decisions.md.
- Design anything non-trivial in docs/design/ first and get it reviewed in a fresh context.

## Commands
- `uv run ruff check . && uv run mypy src && uv run pytest` before every commit.
- Model runs happen on the self-hosted Mac Mini runner (label `ollama`), never on hosted CI.
