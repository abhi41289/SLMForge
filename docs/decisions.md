# Decisions log

| Date | Decision | Why |
| --- | --- | --- |
| 2026-11-30 | Generic core with plug-ins: app targets and domain packs | Engine is domain-independent; open-source friendly |
| 2026-11-30 | First target is Argus; BFSI pack second, only if time and tokens allow | Real-world use case on our own app; no TCS/client data |
| 2026-11-30 | Fields and stage outputs scored from structured JSON, not regex | Fewer false failures, easier to audit |
| 2026-11-30 | Model runs in CI only on a self-hosted Mac Mini runner | Hosted macOS runners can't practically run Ollama |
| 2026-11-30 | Consistency metric and `forge compare` deferred to Later | Protect the first report within 6 weeks |
| pending | Open source vs private; licence | Phase 0 gate, after TCS contract check |
| 2026-11-30 | Heal is scored with hand-written reference specs, not each model's own specs | Stage isolation: a weak generator must not hide a strong healer |
| 2026-11-30 | Flow matching uses keyword sets in the answer key (deterministic) | No judge needed for v1; revisit with 20 hand labels |
| 2026-11-30 | Finding: Argus's healer applies `update_assertion` fixes with no guard | Integration test shows a wrong cart total becomes a passing test when the model proposes it; this is the false heal the report leads with |
| 2026-11-30 | QVAC SDK (Tether) assessed: adopt for evaluation work, not production yet | Fast warm path and reliable JSON-schema output; but 12-min silent P2P failure, zod advisory, unstable 0.x API. See docs/assessments/qvac.md |
| 2026-11-30 | QVAC becomes an optional second runtime for domain packs (Phase 6b), pinned with `fallbackSrc` always set | Lets reports separate model quality from runtime; avoids the registry timeout in CI |
| 2026-11-30 | Small models only (≤4B, fits 8 GB); no 7B/8B comparison | The Mac Mini has 8 GB; the interesting question is what small models can do once Argus is robust to them |
| 2026-11-30 | Argus bugs found by Forge are fixed upstream in Argus, not worked around in Forge scoring | Scores must reflect Argus as shipped at the pinned commit; re-run after each upstream fix |
| 2026-11-30 | Keep a running learnings log in `docs/learnings.md` | One place for what we learned and why plans changed |
| 2026-11-30 | SLM Forge tests the AI inside a product (is this model good enough for this agent step?), scored by product outcomes | Makes the direction explicit; separates us from product testing and from text-quality evals |
| 2026-11-30 | Be a plug-in: DeepEval primary, Promptfoo for model matrices, RAGAS reused for documents; freeze `forge report`, remove after parity | Don't rebuild runners, dashboards and gating that already exist |
| 2026-11-30 | Rankings need ≥30 bug + ≥30 cosmetic cases per model, k=5 repeats, Wilson CIs, pass^k and p95; below that, report "insufficient evidence" | Credibility; averages from 12 cases can't rank models |
| 2026-11-30 | Models chosen from a written candidate set with criteria, anchors kept each run; leaderboards only shortlist | Avoid ad-hoc picks and strawman conclusions |
| 2026-11-30 | Keep a progress tracker (`docs/progress.md`) and re-score the self-assessment after each phase | Honest, visible trend |
| 2026-12-01 | Roadmap tasks carry IDs (`P3b-1`) used in progress.md, branch names and PR titles | Cursor and Claude Code can pick the next unblocked task without context |
| 2026-12-01 | Result rows and manifests use schema v1 (`schema_version`, `trial`, `models_meta`, `runtime`, `prompt_version`); store validates on write; v0 rows load as trial 0 | Needed before `--repeat k` and models_meta; keeps the first live run readable |
| proposed | Minimum evidence counts distinct (fixture, variant, spec) heal cases per model; repeats and seeds don't add cases | Repeats measure reliability, not sample size; seeds keep the same planted bug. Confirm in P3b-4 |
| proposed | Heavier models (7B to 14B) only as an optional reference anchor on rented or hosted compute (Phase 8), labelled "reference" and never compared on latency across hardware | Gives small-model results a ceiling without reversing "small models only". Needs a decision row with option and budget before any run |
| proposed (D1) | Errors are left out of every rate's numerator and denominator and reported as `error_rate` | Today a crashed bug case counts as "caught" and lowers the false-heal rate. Implemented in `forge.aggregate` only; legacy scoring unchanged until accepted. See eval-harness.md §9.1 |
| proposed (D2) | Headline rates pool cases over fixtures (micro); per-fixture rates feed the worst-fixture tail | `ModelScores.metrics()` (macro) and `cases.summarize` (micro) disagree once heal runs on two fixtures |
| proposed (D3) | A heal case whose reference spec already passes on the variant (`initial_status = passed`) is a fixture fault: excluded and listed | Otherwise a planted bug that didn't break the test becomes a false heal the model never caused |
| proposed (D5) | Rows carry `run_id` (schema v1.1, additive) | Provenance must survive export to DeepEval and Promptfoo (CLAUDE.md rule) |
