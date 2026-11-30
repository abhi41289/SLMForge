# Tether QVAC SDK: hands-on assessment

Date: 2026-11-30. Living copy: https://claude.ai/artifact/PN9a4aYQ9zNZapSC7t41Vv

## Verdict

QVAC is a serious, well-engineered local inference SDK. It works out of the box on an 8 GB M1, and once a model is cached it is fast: 65-67 tokens/s and about 100 ms to first token on Llama 3.2 1B. Its error handling is clean, and its schema-constrained JSON output is exactly what document extraction needs.

The rough edges are around the inference core, not in it. First runs are slow (129 s to load a 773 MB model). The P2P model registry fails on restricted networks, but only after a 12-minute timeout. Installs are heavy (1.4-1.9 GB). There is an unpatched high-severity dependency advisory, and the 0.x API breaks often. The best features (stats, `responseFormat`) appear only in the type definitions, not the README.

Adopt it for prototypes and evaluation work now. For production, wait for a 1.0 with a stable API and the dependency fix.

## What was tested

[`@qvac/sdk`](https://www.npmjs.com/package/@qvac/sdk) 0.25.0 (released 27 Nov 2026) from Tether's monorepo [tetherto/qvac](https://github.com/tetherto/qvac) (Apache-2.0).

| Environment | Hardware | What ran |
| --- | --- | --- |
| Mac mini | Apple M1, 8 GB RAM, macOS 27.2.1, Node 22.13.1 | Install, README quickstart cold and warm, structured output, embeddings, error cases, memory |
| Cloud sandbox | Linux x86_64, 4 vCPU, 15 GB RAM, Node 22.23.5, behind an HTTPS-only proxy | Install, npm audit, registry download under a restricted network, source and test review |

Test models: `LLAMA_3_2_1B_INST_Q4_0` (773 MB) for completions and `EMBEDDINGGEMMA_300M_Q4_0` (280.5 MB) for embeddings, both built-in catalog constants.

## Results

Every test on the Mac mini completed without a hang, and every error came back within 1.5 s. Timings are the SDK's own `await result.stats` unless noted.

### Install
| Metric | Mac mini (M1) | Cloud (Linux x64) |
| --- | --- | --- |
| `npm install @qvac/sdk@0.25.0` | 1 min 40 s, 240 packages | 33 s, 220 packages |
| node_modules size | 1.4 GB | 1.9 GB (includes a 157 MB CUDA build) |
| Warnings | EBADENGINE: two Bare deps want Node 22.21+ or 24.9+; it still ran on 22.13 | None |
| npm audit | 3 high | 3 high |

The audit finding is zod below 4.6.6 ([GHSA-mrhx-c7xc-m3w5](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5), memory exhaustion on oversized collections), pulled in by `@qvac/inference`. npm's only suggested fix is downgrading to SDK 0.21.1.

### Completion: Llama 3.2 1B Q4_0 on the M1
| Metric | Cold (first run) | Warm run 1 | Warm run 2 |
| --- | --- | --- | --- |
| Wait before the first downloaded byte | 17.7 s | cached | cached |
| Download | 101 s at about 7.6 MB/s | cached | cached |
| `loadModel` total | 129.2 s | 2.90 s | 2.45 s |
| Time to first token | 514 ms | 101 ms | 100 ms |
| Generation speed | 48.6 tokens/s | 64.9 tokens/s | 67.1 tokens/s |
| Prompt processing | 81.7 tokens/s | 414 tokens/s | 420 tokens/s |
| Peak RSS of the worker process | 977 MB | 1,200 MB | 969 MB |

It ran on the GPU (`backendDevice: gpu`). `unloadModel` took 58 ms. Output length varied between runs (30, 45 and 39 tokens) under default sampling.

In the cloud sandbox, the same `loadModel` downloaded 0 bytes over the P2P registry and failed after about 12 minutes with `MODEL_LOAD_FAILED` (code 52200, cause `REQUEST_TIMEOUT`). The message names the fix: pass a `fallbackSrc`.

### Structured output: invoice extraction, 10 trials each
Input: "Invoice from Acme Corp for $1,250.00 dated 2026-03-14". Expected: name, the numeric amount 1250, and the date.

| Mode | Valid JSON | All fields correct | Avg latency |
| --- | --- | --- | --- |
| No constraint | 4/10 | 2/10 | 809 ms |
| `responseFormat: json_object` | 10/10 | 2/10 (6/10 if a string amount is allowed) | 626 ms |
| `responseFormat: json_schema` | 10/10 | 8/10 | 637 ms |

Without a constraint, the model wrapped JSON in Markdown fences and added chatter. With `json_schema`, both misses set the name to "Invoice from Acme Corp": the grammar fixes the shape, not the values. That's a limit of the 1B model, not of the SDK.

### Embeddings: EmbeddingGemma 300M Q4_0
- Cold load 46.3 s (40.2 s download at about 7.0 MB/s). Vectors have 768 dimensions and are L2-normalised.
- Per-call latency 107, 16 and 13 ms (the first includes warm-up).
- Cosine similarity: 0.846 for a paraphrase pair, 0.20 for unrelated pairs. That's good separation.
- Bug: per-call `stats` accumulate across calls (totalTokens 9, 19, 31 over three separate `embed()` calls).

### Error handling
| Call | Error class and code | Message |
| --- | --- | --- |
| `completion` with an unknown modelId | `RPCError`, MODEL_NOT_FOUND, 52002 | Model with ID "does-not-exist-123" not found |
| `loadModel` with a missing file path | `ModelLoadFailedError`, MODEL_LOAD_FAILED, 52200 | Failed to locate llamacpp-completion model file |
| `loadModel` with a path and no `modelType` | `ModelTypeRequiredError`, MODEL_TYPE_REQUIRED, 50008 | modelType is required… (lists the valid types) |

In every case the process exited cleanly, with no orphaned `bare` worker left behind.

## Strengths
- **Fast warm path on modest hardware.** 65-67 tokens/s and about 100 ms to first token for a 1B model on an 8 GB M1, with the worker peaking around 1 GB.
- **Built-in metrics.** `await result.stats` returns time to first token, tokens/s, prompt and generated token counts and the backend device.
- **Grammar-constrained JSON.** `responseFormat` with `json_schema` compiles to a llama.cpp GBNF grammar. Valid JSON went from 4/10 to 10/10, and correct extraction from 2/10 to 8/10, at lower latency.
- **Clean failure behaviour.** Typed errors with stable numeric codes, actionable messages, and no orphaned worker processes.
- **Breadth.** One API covers completion, embeddings, rerank, transcription, TTS, translation, OCR, diffusion and more. The catalog exports 496 model constants, and Hugging Face downloads are checked against the Hub's SHA-256.
- **Engineering discipline.** The repo has 120 unit-test files, many covering worker lifecycle, plus a separate consumer e2e package and detailed release notes with migration code.
- **Open licence.** Apache-2.0, with Python and Kotlin clients shipped at the same version.

## Issues and gaps
Ranked by how much they would hurt a team adopting it today.

| # | Issue | Evidence | Impact |
| --- | --- | --- | --- |
| 1 | Registry download fails slowly on restricted networks | Behind an HTTPS-only proxy: 0 bytes for about 12 min, then `REQUEST_TIMEOUT`, with no progress events | Corporate and CI networks wait 12 min before learning they need `fallbackSrc` |
| 2 | Unpatched high-severity dependency | npm audit: 3 high via zod below 4.6.6; the only fix offered is a breaking downgrade | Fails most enterprise security gates |
| 3 | Frequent breaking changes | About 30 releases from 0.12 to 0.25, with 24 "Breaking" headings; 0.25 removed the whole RAG API | Pinning is mandatory and upgrades cost real time |
| 4 | Slow, opaque cold start | 17.7 s before the first byte with no progress event; 129 s total for a 773 MB model | Poor first-run experience; hard to diagnose |
| 5 | Heavy footprint | node_modules 1.4-1.9 GB; disk use peaks at about 2x the model size during a download | A problem for CI caches, containers and small devices |
| 6 | Key features documented only in type files | Stats, `final`, `events`, `responseFormat`, `close()`, the cache location (`~/.qvac`) and the minimum Node version are missing from the README | Users miss the best features or guess |
| 7 | Embedding stats accumulate across calls | totalTokens 9, 19, 31 over three separate calls | Per-call metrics look wrong; likely a bug |
| 8 | Inconsistent error typing | MODEL_NOT_FOUND arrives as a generic `RPCError`, while load errors have their own classes | Callers can't rely on `instanceof` checks alone |
| 9 | Non-deterministic by default | The same prompt gave 30, 45 and 39 tokens | Evals need an explicit seed and temperature |

The docs site was unreachable from the sandbox, so the docs findings come from the README, the bundled docs and the type files.

## Fit for SLM Forge
QVAC fits as one of the runtimes SLM Forge evaluates against, and it doubles as a real system under test. `result.stats` gives per-run speed metrics for free. `responseFormat` with `json_schema` matches the "models return critical fields as JSON" decision. And the invoice test above is already a small golden-set case.

Two cautions. Pin `@qvac/sdk` to an exact version and cache `~/.qvac` on the CI runner, because cold loads take minutes and the API breaks between minor versions. And always pass a `fallbackSrc`, so a blocked P2P network fails fast instead of after 12 minutes. See [design/runners.md](../design/runners.md) and roadmap Phase 6b.

## Not tested
Expo and React Native on phones, Windows, CUDA or Vulkan GPUs, models above 1B, long contexts, concurrent requests, tool calling, transcription, TTS, OCR, translation, diffusion, `@qvac/rag`, P2P sharing between devices, and whether a fixed seed makes output reproducible.

## Sources
- [@qvac/sdk on npm](https://www.npmjs.com/package/@qvac/sdk)
- [tetherto/qvac on GitHub](https://github.com/tetherto/qvac): `packages/sdk` README, CHANGELOG.md, TESTING.md and the test folder
- [GHSA-mrhx-c7xc-m3w5](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5)
