# Design note: model runtimes (Ollama now, QVAC optional)

Status: proposal. Applies to domain packs (document tasks), where SLM Forge calls the model directly. App targets such as Argus pick their own runtime through their bridge.

## Why

The [QVAC assessment](../assessments/qvac.md) showed that QVAC gives two things SLM Forge needs: grammar-constrained JSON (`responseFormat: json_schema`) and built-in per-call stats (time to first token, tokens/s, token counts). Testing the same model on two runtimes also tells a buyer whether a score belongs to the model or to the runtime.

## Shape

A runtime is a plug-in with one call:

```
complete(model, prompt, schema | None, seed, temperature) -> {text, json, stats: {ttft_ms, tokens_per_s, prompt_tokens, output_tokens}, runtime: {name, version}}
```

| Runtime | How SLM Forge calls it | JSON constraint | Stats |
| --- | --- | --- | --- |
| Ollama (default) | HTTP `/api/chat` with `format` = JSON schema | Yes | From the response (`eval_count`, `eval_duration`) |
| QVAC (optional) | Small Node bridge (`runtimes/qvac/bridge.mjs`), using the same JSON-in, JSON-out protocol as target bridges | `responseFormat: json_schema` | `await result.stats` |

The runtime name and version go into every result row and into the manifest, so a report never mixes them silently.

## QVAC rules (from the assessment)

- Pin `@qvac/sdk` to an exact version in `runtimes/qvac/package.json`, and commit the lockfile.
- Always set `fallbackSrc` to a Hugging Face URL or a local GGUF. Never rely on the P2P registry in CI.
- Pre-warm and cache `~/.qvac` on the Mac Mini runner. Exclude cold-load time from latency metrics and report it separately.
- Always pass an explicit seed and temperature.
- `npm audit` must be clean, or the advisory acknowledged in `docs/decisions.md`, before a QVAC result is published.
- Read per-call embedding stats with care until the accumulation bug is fixed.
