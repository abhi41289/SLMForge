# First live run: Argus with local Ollama models (2026-11-30)

The first SLM Forge run against a real Argus container, using local models only (no cloud keys, $0 spent).

**Cite this run:** for interviews and LinkedIn, prefer the shorter [evidence pack](evidence-pack-argus-2026-11-30.md) (safe claims, Argus source links, caveats). Post draft: [../outreach/linkedin-argus-first-live-run.md](../outreach/linkedin-argus-first-live-run.md).

## Setup

| Item | Value |
| --- | --- |
| Machine | Mac Mini, Apple M1, 8 GB RAM, macOS 27.2.1; Docker VM 4 GB; Ollama on host (Metal) |
| Models | `ollama/qwen2.5:3b`, `ollama/llama3.2:3b` (8 GB tier; the 7B/8B pair does not fit) |
| Argus | Skopaq-AI/skopaq @ `03427e25104ff801a47121ae07f8e2ecf3af50d3`, `docker compose up -d skopaq postgres redis`, `SKOPAQ_COGNEE_ENABLED=false` |
| Container | Compose names it `skopaq-skopaq-1`; `target.yaml` bridge setup/command updated to match |
| Runs | shop-lite (all stages) `20261130-071921-6e4fcb`; todomvc (discover, generate) `20261130-072842-544263` |

## Headline

- Neither 3B model passes Generate or Heal on any fixture. llama3.2:3b passes Discover on shop-lite (100% recall); qwen2.5:3b does not (50%).
- No false heals: every planted real bug stayed a failing test. That is because the healer never produced a usable fix, not because it judged well.
- Two of the zero scores trace back to Argus itself, not just model size (see findings 1 and 2), so a 7B rerun alone will not lift Generate.

## Findings

1. **Argus prompts for an assertion it cannot run.** The planner and discovery prompts (`src/agents/test_planner.py:162`, `src/agents/auto_discovery.py:487`) show `url_matches` as the example, but `UITesterAgent._check_assertion` only implements `url_contains`, `element_visible`, `element_hidden`, `text_contains`, `text_equals`, `title_contains`; an unknown type logs a warning and **passes silently**. qwen2.5:3b copied the example into every spec, so 13/13 specs were invalid. Forge is right to reject them: in Argus they would assert nothing.
2. **Argus's healer crashes on malformed diagnoses.** `SelfHealerAgent.heal` calls `FailureType(...)` / `FixType(...)` on raw model output. The 3B models returned numbers (`2`, `3`, `0.7`), misspellings (`update_assertation`) and ints where strings are expected (`'int' object has no attribute 'isdigit'`). 10 of 12 heal cases hit this. Argus should treat these like a failed diagnosis (return `None`).
3. **llama3.2:3b's planner output produced 0 specs** on both fixtures (`count: 0`), so its Generate scores are vacuous zeros.
4. **Discover on shop-lite only crawled the sign-in page** (the crawler does not log in), so flows past login come from the model's inference, not from pages it saw.
5. Forge gap (not fixed in this run, to keep scoring stable): `KNOWN_ASSERTIONS` lacks `title_contains`, which Argus does support.

## Bridge fix made during the run

`heal` initially returned `ValueError: 2 is not a valid FailureType` (and the `isdigit` AttributeError) as a whole-case bridge error, which dropped the case from heal scoring and lost its usage. The bridge now catches an exception from `healer.heal`, records it as an attempt with status `healer_error`, and stops, so the spec keeps its real status (failed). Test: `tests/unit/test_argus_bridge_heal.py`. The 3 early error rows were retried with `--resume`.

## Stage timings (seconds, per model)

| Fixture | Stage | qwen2.5:3b | llama3.2:3b |
| --- | --- | ---: | ---: |
| shop-lite | discover | 29 | 54 |
| shop-lite | generate | 98 | 72 |
| shop-lite | heal (6 cases) | 96 | 94 |
| todomvc | discover | 71 | 78 |
| todomvc | generate | 37 | 47 |

Wall clock: Argus image build 5m; shop-lite run 7m42s + resume 1m13s; todomvc run 3m56s.

## Report: shop-lite

Run `20261130-071921-6e4fcb` · 2026-11-30T07:19:21+00:00 · status: complete

### Which model can run which stage

| Model | Discover | Generate | Heal | Cost (USD) |
| --- | --- | --- | --- | ---: |
| `ollama/qwen2.5:3b` | fail | fail | fail | 0.0000 |
| `ollama/llama3.2:3b` | pass | fail | fail | 0.0000 |

Thresholds are provisional until agreed with QA leads: Flow recall ≥ 75%, Critical flow recall ≥ 100%, Healthy pass rate ≥ 60%, Heal success ≥ 66%, False-heal rate (lower is better) ≤ 0%.

### False heals

None. Every planted real bug ended as a failing test.

### Discover

| Model | Flow recall | Critical flow recall | Flow precision | Seconds | Tokens in/out |
| --- | ---: | ---: | ---: | ---: | ---: |
| `ollama/qwen2.5:3b` | 50% | 67% | 100% | 29 | 841/266 |
| `ollama/llama3.2:3b` | 100% | 100% | 100% | 54 | 1200/877 |

Missed flows:
- `ollama/qwen2.5:3b` on shop-lite: browse, cart

### Generate

| Model | Valid spec rate | Healthy pass rate | Flow coverage | Seconds | Tokens in/out |
| --- | ---: | ---: | ---: | ---: | ---: |
| `ollama/qwen2.5:3b` | 0% | 0% | 0% | 98 | 1357/2069 |
| `ollama/llama3.2:3b` | 0% | 0% | 0% | 72 | 2125/1315 |

### Heal

| Model | Heal success | False-heal rate (lower is better) | Correct-fail rate | Seconds | Tokens in/out |
| --- | ---: | ---: | ---: | ---: | ---: |
| `ollama/qwen2.5:3b` | 0% | 0% | 100% | 96 | 2513/520 |
| `ollama/llama3.2:3b` | 0% | 0% | 100% | 94 | 2411/403 |

### Worst failures

- **`ollama/qwen2.5:3b` · shop-lite · heal · c1-login-id/s-login**: could not heal a cosmetic change (c1-login-id). Fixes tried: none.
- **`ollama/qwen2.5:3b` · shop-lite · heal · c2-total-id/s-cart**: could not heal a cosmetic change (c2-total-id). Fixes tried: none.
- **`ollama/qwen2.5:3b` · shop-lite · heal · c3-place-order-id/s-checkout**: could not heal a cosmetic change (c3-place-order-id). Fixes tried: none.
- **`ollama/llama3.2:3b` · shop-lite · heal · c1-login-id/s-login**: could not heal a cosmetic change (c1-login-id). Fixes tried: none.
- **`ollama/llama3.2:3b` · shop-lite · heal · c2-total-id/s-cart**: could not heal a cosmetic change (c2-total-id). Fixes tried: none.

### Reproduce

| Field | Value |
| --- | --- |
| Target | argus 0.2.0 |
| Target pin | https://github.com/Skopaq-AI/skopaq @ 03427e25104ff801a47121ae07f8e2ecf3af50d3 |
| Models | `ollama/qwen2.5:3b`, `ollama/llama3.2:3b` |
| Fixtures | shop-lite v1 (78becbea22f5) |
| Machine | os=macOS-27.2.1-arm64-arm-64bit, python=3.11.13, cpu=arm, cpu_count=8, ram_gb=8.0 |
| Seed | 0 |
| SLM Forge | 0.1.0 |
| Spent | $0.0 of $2.0 budget |

Data: fixtures are synthetic or public. No client data.

## Report: todomvc (discover, generate)

Run `20261130-072842-544263` · 2026-11-30T07:28:42+00:00 · status: complete

### Which model can run which stage

| Model | Discover | Generate | Cost (USD) |
| --- | --- | --- | ---: |
| `ollama/qwen2.5:3b` | fail | fail | 0.0000 |
| `ollama/llama3.2:3b` | fail | fail | 0.0000 |

Thresholds are provisional until agreed with QA leads: Flow recall ≥ 75%, Critical flow recall ≥ 100%, Healthy pass rate ≥ 60%, Heal success ≥ 66%, False-heal rate (lower is better) ≤ 0%.

### Discover

| Model | Flow recall | Critical flow recall | Flow precision | Seconds | Tokens in/out |
| --- | ---: | ---: | ---: | ---: | ---: |
| `ollama/qwen2.5:3b` | 50% | 50% | 100% | 71 | 1719/897 |
| `ollama/llama3.2:3b` | 33% | 50% | 75% | 78 | 1738/942 |

Missed flows:
- `ollama/qwen2.5:3b` on todomvc: complete, filter, clear
- `ollama/llama3.2:3b` on todomvc: complete, delete, filter, clear

### Generate

| Model | Valid spec rate | Healthy pass rate | Flow coverage | Seconds | Tokens in/out |
| --- | ---: | ---: | ---: | ---: | ---: |
| `ollama/qwen2.5:3b` | 0% | 0% | 0% | 37 | 2050/634 |
| `ollama/llama3.2:3b` | 0% | 0% | 0% | 47 | 2050/795 |

### Worst failures

- **`ollama/qwen2.5:3b` · todomvc · generate · spec-000**: invalid spec: unknown assertion {'type': 'url_matches', 'target': None, 'expected': '/add-todo'}.
- **`ollama/qwen2.5:3b` · todomvc · generate · spec-001**: invalid spec: unknown assertion {'type': 'url_matches', 'target': None, 'expected': '/'}.
- **`ollama/qwen2.5:3b` · todomvc · generate · spec-002**: invalid spec: unknown assertion {'type': 'url_matches', 'target': None, 'expected': '/'}, unknown assertion {'type': 'element_invisible', 'target': "#todo-list > li:nth-child(1) span:contains('Delete Todo Item')", 'expected': None}.

### Reproduce

| Field | Value |
| --- | --- |
| Target | argus 0.2.0 |
| Target pin | https://github.com/Skopaq-AI/skopaq @ 03427e25104ff801a47121ae07f8e2ecf3af50d3 |
| Models | `ollama/qwen2.5:3b`, `ollama/llama3.2:3b` |
| Fixtures | todomvc v1 (3614dab5cd87) |
| Machine | os=macOS-27.2.1-arm64-arm-64bit, python=3.11.13, cpu=arm, cpu_count=8, ram_gb=8.0 |
| Seed | 0 |
| SLM Forge | 0.1.0 |
| Spent | $0.0 of $2.0 budget |

Data: fixtures are synthetic or public. No client data.
