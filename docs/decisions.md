# Decisions log

| Date | Decision | Why |
| --- | --- | --- |
| 2026-11-30 | Generic core with plug-ins: app targets and domain packs | Engine is domain-independent; open-source friendly |
| 2026-11-30 | First target is Argus; BFSI pack second, only if time and tokens allow | Real-world use case on our own app; no TCS/client data |
| 2026-11-30 | Fields and stage outputs scored from structured JSON, not regex | Fewer false failures, easier to audit |
| 2026-11-30 | Model runs in CI only on a self-hosted Mac Mini runner | Hosted macOS runners can't practically run Ollama |
| 2026-11-30 | Consistency metric and `forge compare` deferred to Later | Protect the first report within 6 weeks |
| pending | Open source vs private; licence | Phase 0 gate, after TCS contract check |
