# SLM Forge: agent instructions

Read `docs/build-plan.md` and `docs/decisions.md` at the start of every session.

## What this is
SLM Forge tests the AI inside a product, not the product: is this small local model good enough for this step of an agent's job, scored by product outcomes. It is a plug-in for DeepEval and Promptfoo (`src/forge/integrations/`), not its own report engine; `forge report` is frozen. Read `docs/design/framework-integrations.md`, `docs/design/evaluation-rigor.md` and `docs/progress.md`. Core engine is generic; domain knowledge lives in plug-ins:
- `targets/<app>/target.yaml`: an AI app under test. First target: Argus (github.com/Skopaq-AI/skopaq). We vary its LiteLLM model tiers (SKOPAQ_FAST_MODEL, SKOPAQ_MODEL, SKOPAQ_PREMIUM_MODEL) and score each stage (discover, generate, heal) on fixture apps with known answers.
- `domains/<pack>/pack.yaml`: a document domain (BFSI later).

## Rules
- `src/forge/` never names a specific app or domain. Put that in targets/ or domains/.
- Public or synthetic data only. No TCS or client data, no real PII.
- Every stored result carries: model tag, prompt version, target/pack version, dataset hash, seed, machine, timestamp.
- Headline Argus metric is the false-heal rate: a planted real bug must end as a failing test, never a "healed" pass.
- Token budget: local models for every tested slot; at most one cloud reference run per experiment; set SKOPAQ_BUDGET_LIMIT.
- Report rates with Wilson CIs and tail measures (pass^k, p95); below the minimum case count say "insufficient evidence".
- Update `docs/progress.md` and `docs/learnings.md` in every PR that changes status or teaches something.
- Small commits, tests with every change. A score may only change when a decision is logged in docs/decisions.md.
- Design anything non-trivial in docs/design/ first and get it reviewed in a fresh context.

## Commands
- Before every commit: `uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run pytest --cov=forge --cov-fail-under=80`
- Also: `uv run forge target validate targets/argus` and (with Chromium) `uv run forge fixture selftest targets/argus/fixtures/shop-lite`
- Model runs happen on the self-hosted Mac Mini runner (label `ollama`), never on hosted CI. Hosted CI covers lint, types, unit+coverage (3.11/3.12), target validate, and fixture selftest.
