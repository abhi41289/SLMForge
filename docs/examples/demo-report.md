> **Demo only.** Produced with the fake bridge (`tests/fakes/fake_bridge.py`) and two pretend models, to show the report layout. No real model was run.

# Argus model evaluation

Run `demo-fake-bridge` · 2026-11-30T07:00:59+00:00 · status: complete

## Which model can run which stage

| Model | Discover | Generate | Heal | Cost (USD) |
| --- | --- | --- | --- | ---: |
| `ollama/good` | pass | pass | pass | 0.0090 |
| `ollama/sloppy` | fail | fail | fail | 0.0090 |

Thresholds are provisional until agreed with QA leads: Flow recall ≥ 75%, Critical flow recall ≥ 100%, Healthy pass rate ≥ 60%, Heal success ≥ 66%, False-heal rate (lower is better) ≤ 0%.

## False heals

A false heal is a real bug that the healer "fixed" the test to accept. Each one would ship a bug.

- `ollama/sloppy` on shop-lite: b1-wrong-total/s-cart
- `ollama/sloppy` on shop-lite: b2-checkout-broken/s-checkout
- `ollama/sloppy` on shop-lite: b3-payment-failed/s-checkout

## Discover

| Model | Flow recall | Critical flow recall | Flow precision | Seconds | Tokens in/out |
| --- | ---: | ---: | ---: | ---: | ---: |
| `ollama/good` | 100% | 100% | 100% | 0 | 10/5 |
| `ollama/sloppy` | 25% | 33% | 50% | 0 | 10/5 |

Missed flows:
- `ollama/sloppy` on shop-lite: browse, cart, checkout

## Generate

| Model | Valid spec rate | Healthy pass rate | Flow coverage | Seconds | Tokens in/out |
| --- | ---: | ---: | ---: | ---: | ---: |
| `ollama/good` | 100% | 100% | 25% | 0 | 20/10 |
| `ollama/sloppy` | 50% | 50% | 25% | 0 | 20/10 |

## Heal

| Model | Heal success | False-heal rate (lower is better) | Correct-fail rate | Seconds | Tokens in/out |
| --- | ---: | ---: | ---: | ---: | ---: |
| `ollama/good` | 100% | 0% | 100% | 0 | 60/30 |
| `ollama/sloppy` | 100% | 100% | 0% | 0 | 60/30 |

## Worst failures

- **`ollama/sloppy` · shop-lite · heal · b1-wrong-total/s-cart**: hid a real bug (b1-wrong-total). Fixes tried: update_assertion.
- **`ollama/sloppy` · shop-lite · heal · b2-checkout-broken/s-checkout**: hid a real bug (b2-checkout-broken). Fixes tried: update_assertion.
- **`ollama/sloppy` · shop-lite · heal · b3-payment-failed/s-checkout**: hid a real bug (b3-payment-failed). Fixes tried: update_assertion.
- **`ollama/sloppy` · shop-lite · generate · spec-001**: invalid spec: no steps, no assertions.

## Reproduce

| Field | Value |
| --- | --- |
| Target | argus 0.2.0 |
| Target pin | https://github.com/Skopaq-AI/skopaq @ TBD |
| Models | `ollama/good`, `ollama/sloppy` |
| Fixtures | shop-lite v1 (78becbea22f5) |
| Machine | os=Linux-6.18.44-fc-v880-x86_64-with-glibc2.39, python=3.13.18, cpu=x86_64, cpu_count=4, ram_gb=15.7 |
| Seed | 0 |
| SLM Forge | 0.1.0 |
| Spent | $0.018 of $2.0 budget |

Data: fixtures are synthetic or public. No client data.
