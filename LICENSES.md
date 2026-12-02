# Third-party licences

SLM Forge itself is intended to ship under Apache-2.0 (see open-source checklist in `docs/roadmap.md`). This file lists **models**, **fixtures**, and **tools** we depend on so a reviewer can see what we redistribute or call.

Rows marked **unverified** need a Mac / docs check in P3b-6 (candidate-set verify) before any public release.

## Models

Tags match `targets/*/target.yaml` (`ollama/<name>`) and candidate set v1 in `docs/design/evaluation-rigor.md`.

| Tag | Family | Parameters | Quant (typical) | Licence | Licence URL | Allowed use (summary) | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `ollama/qwen2.5:3b` | Qwen2.5 | 3B | Q4_K_M | Apache-2.0 | https://github.com/QwenLM/Qwen2.5/blob/main/LICENSE | Use, modify, redistribute | unverified (licence text not re-read this session) |
| `ollama/llama3.2:3b` | Llama 3.2 | 3B | Q4_K_M | Llama 3.2 Community License | https://www.llama.com/llama3_2/license/ | Use under Meta’s community terms; distribution limits apply | unverified |
| `ollama/qwen3:4b` | Qwen3 | 4B | Q4_K_M | Apache-2.0 | https://github.com/QwenLM/Qwen3/blob/main/LICENSE | Use, modify, redistribute | unverified |
| `ollama/gemma3:4b` | Gemma 3 | 4B | Q4_K_M | Gemma Terms of Use | https://ai.google.dev/gemma/terms | Use under Google’s Gemma terms | unverified |
| `ollama/phi4-mini` | Phi-4-mini | ~3.8B | Q4_K_M | MIT | https://huggingface.co/microsoft/Phi-4-mini-instruct | Use, modify, redistribute | unverified |
| `ollama/qwen2.5-coder:3b` | Qwen2.5-Coder | 3B | Q4_K_M | Apache-2.0 | https://github.com/QwenLM/Qwen2.5-Coder/blob/main/LICENSE | Use, modify, redistribute | unverified |
| `ollama/qwen3:1.7b` | Qwen3 | 1.7B | Q4_K_M | Apache-2.0 | https://github.com/QwenLM/Qwen3/blob/main/LICENSE | Use, modify, redistribute | unverified |

We do not vendor model weights in this repo. Runs pull them via Ollama on the evaluator’s machine.

## Fixtures

| Name | Source | Licence | Notes |
| --- | --- | --- | --- |
| `shop-lite` | Written for SLM Forge | Apache-2.0 (with this repo) | Synthetic shop; no real PII |
| `todomvc` | [TodoMVC](https://github.com/tastejs/todomvc) (TasteJS) | MIT | Public demo app; answer key is ours |
| `loan-form` (planned P2-6) | To be written for SLM Forge | Apache-2.0 (with this repo) | Synthetic; no real PAN/PII |
| `admin-table` (planned P2-9) | To be written for SLM Forge | Apache-2.0 (with this repo) | Synthetic |

## Tools and libraries

| Component | Licence | Licence URL | Role |
| --- | --- | --- | --- |
| DeepEval | Apache-2.0 | https://github.com/confident-ai/deepeval/blob/main/LICENSE | Primary metrics / test-run UI |
| Promptfoo | MIT | https://github.com/promptfoo/promptfoo/blob/main/LICENSE | Model matrix |
| Playwright | Apache-2.0 | https://github.com/microsoft/playwright/blob/main/LICENSE | Fixture self-test executor |
| Typer | MIT | https://github.com/fastapi/typer/blob/main/LICENSE | CLI |
| Pydantic | MIT | https://github.com/pydantic/pydantic/blob/main/LICENSE | Schemas |
| Argus / Skopaq (`targets/argus` pin) | unverified | https://github.com/Skopaq-AI/skopaq | First agent under test; not redistributed as source in this repo |

When the open-source checklist runs (Phase 7), re-check every **unverified** row and drop the mark.
