# Evidence pack: Argus first live run (for interviews / LinkedIn)

**Date of run:** 30 Nov 2026 (Asia/Calcutta · machine times recorded as UTC in result rows)  
**Primary source:** [2026-11-30-first-live-run.md](2026-11-30-first-live-run.md)  
**Self-assessment context:** [slm-forge-self-assessment.md](../assessments/slm-forge-self-assessment.md) (4.6/10 — believe bug findings, not model rankings yet)  
**LinkedIn draft:** [../outreach/linkedin-argus-first-live-run.md](../outreach/linkedin-argus-first-live-run.md)

This page is the **citeable summary**. Use it in interviews, CV bullets, and posts. The full tables and reproduce block stay in the primary results doc.

## One-line claim (safe to say)

> I built a local SLM eval harness for a self-healing E2E agent (Argus). The first $0 Mac Mini run did not produce a model ranking — it found two real product bugs that made small-model Generate/Heal look worse than the models alone explain.

## What was measured

| Item | Value |
| --- | --- |
| System under test | Argus (Skopaq self-healing E2E): discover → generate → heal |
| Pin | [`Skopaq-AI/skopaq@03427e2`](https://github.com/Skopaq-AI/skopaq/tree/03427e25104ff801a47121ae07f8e2ecf3af50d3) |
| Models | `ollama/qwen2.5:3b`, `ollama/llama3.2:3b` |
| Hardware | Mac Mini M1, 8 GB RAM; Docker VM 4 GB; Ollama on host; **$0** cloud spend |
| Fixtures | `shop-lite` (discover/generate/heal), `todomvc` (discover/generate) |
| Headline metric | **False-heal rate** — a planted real bug must stay a failing test |

## Outcome snapshot (shop-lite)

| Model | Discover | Generate | Heal | False heals |
| --- | --- | --- | --- | --- |
| `qwen2.5:3b` | fail (flow recall 50%) | fail (0% valid specs) | fail (0% heal success) | 0 |
| `llama3.2:3b` | pass (flow recall 100%) | fail (0 specs) | fail (0% heal success) | 0 |

**Honest caveat on “0 false heals”:** every planted bug stayed failing because the healer never produced a usable fix — not because diagnosis quality was proven. Per model there were only **3 bug + 3 cosmetic** heal cases (1 trial). That is enough to trust *findings*, not enough to *rank* models.

## Product bugs found in Argus (independently re-checkable)

### Bug A — Prompt teaches an assertion the runner cannot evaluate

| | |
| --- | --- |
| **Symptom** | `qwen2.5:3b` emitted `url_matches` in **13/13** generated specs; Forge correctly rejected them as invalid. |
| **Root cause** | Planner / discovery prompts use `url_matches` as the example assertion type. `UITesterAgent._check_assertion` implements `url_contains`, visibility, text, and title only. Unknown types log a warning and **pass silently**. |
| **Evidence in Argus** | Prompt example: [`test_planner.py` example assertions](https://github.com/Skopaq-AI/skopaq/blob/03427e25104ff801a47121ae07f8e2ecf3af50d3/src/agents/test_planner.py) (`"type": "url_matches"`). Same pattern in [`auto_discovery.py`](https://github.com/Skopaq-AI/skopaq/blob/03427e25104ff801a47121ae07f8e2ecf3af50d3/src/agents/auto_discovery.py). Silent pass path: [`ui_tester.py` `_check_assertion` else branch](https://github.com/Skopaq-AI/skopaq/blob/03427e25104ff801a47121ae07f8e2ecf3af50d3/src/agents/ui_tester.py). |
| **Why it matters** | In production those specs would assert nothing — green tests with no check. |

### Bug B — Healer crashes on untrusted model output

| | |
| --- | --- |
| **Symptom** | **10 of 12** heal cases hit healer exceptions (`ValueError` on enum, `'int' object has no attribute 'isdigit'`, misspellings like `update_assertation`). |
| **Root cause** | `SelfHealerAgent.heal` constructs `FailureType(...)` / `FixType(...)` and calls `.isdigit()` on raw LLM fields without coercion. |
| **Evidence in Argus** | [`self_healer.py`](https://github.com/Skopaq-AI/skopaq/blob/03427e25104ff801a47121ae07f8e2ecf3af50d3/src/agents/self_healer.py) — enum construction and timeout parsing assume well-formed strings. |
| **Why it matters** | Small / local models are exactly the runtime Argus wants for cost and sovereignty; untrusted JSON must fail closed as “no heal”, not crash the stage. |

### Additional product risk (proposed, not yet fixed)

Integration coverage showed `update_assertion` can turn a planted wrong cart total into a passing test. That is why **false-heal rate** is the headline metric. Proposal text is tracked as roadmap **P3-11**.

## What SLM Forge changed during the run

The Argus bridge used to treat healer exceptions as whole-case bridge errors (row dropped from heal scoring). It now records `healer_error` on the attempt and keeps the spec’s real failed status (`tests/unit/test_argus_bridge_heal.py`).

Patches for Bugs A and B were written for Argus and pass Argus’s own suite locally; **landing them on `Skopaq-AI/skopaq` main is still open** (progress **P3-4**). Do not claim “fixed upstream” until that merge + re-pin + re-run exist.

## How to use this as evidence later

| Channel | What to point at |
| --- | --- |
| Interview / CV | This evidence pack + the one-line claim above |
| Deep dive | Full [results doc](2026-11-30-first-live-run.md) with stage tables and reproduce block |
| Public post | [LinkedIn draft](../outreach/linkedin-argus-first-live-run.md) — paste, then link this pack after merge |
| Sceptic check | Self-assessment 4.6/10; Wilson note on thin false-heal sample in [learnings](../learnings.md) |

## What we still need before stronger claims

1. Land Argus patches upstream → re-pin → before/after re-run (**P3-4 → P3-8**).  
2. Scale to ≥30 bug + ≥30 cosmetic cases per model and `--repeat k` (**P2-5…**, **P3b-1**).  
3. Only then publish model “qualifies / does not qualify” language with CIs and tails.

Until then, the durable story is: **outcome-based eval found real agent defects on day one, at $0, on local SLMs.**
