# LinkedIn post draft — Argus first live run

**Status:** draft for Abhishek to post. Do not auto-post.  
**Evidence to link after this PR merges:**  
`https://github.com/abhi41289/SLMForge/blob/main/docs/results/evidence-pack-argus-2026-11-30.md`  
(Until merge, use the PR URL for the evidence pack file.)

**Companion portfolio piece (optional second sentence / comment):**  
`https://github.com/abhi41289/playwright-ai-assertions` — online Playwright semantic assertions; SLM Forge is the offline / agent-stage side.

---

## Recommended post (copy-paste)

Most “LLM eval” demos stop at a pretty score table.

I wanted something a QA lead would trust: **does this small local model do a real job inside a real agent — and can we catch when the agent itself is broken?**

So I built **SLM Forge** and pointed it at **Argus** (Skopaq’s self-healing E2E engine: discover → generate → heal).

First live run on an 8 GB Mac Mini, **$0** cloud spend, two 3B Ollama models:

- Neither model cleared Generate or Heal on the fixtures.
- That was not only “models are small.” The harness surfaced **two Argus product bugs**:
  1. Prompts teach `url_matches`, but the UI runner doesn’t implement it — unknown assertions **pass silently**, so generated tests can assert nothing.
  2. The healer crashes on malformed model JSON (enums / ints) instead of failing closed as “no heal.”

Headline metric isn’t fluency. It’s **false-heal rate**: a planted real bug must stay a failing test. A healer that greens over regressions is worse than no healing.

I’m deliberately *not* publishing a model leaderboard from this run — the sample is still too thin for rankings. The durable result is the defect trail + a reproducible evidence pack in the repo.

If you work on sovereign / on-prem AI quality gates, outcome-based agent eval, or Playwright + LLM CI: happy to compare notes.

#AIQuality #SDET #LLMOps #Playwright #Ollama #QualityEngineering

---

## Shorter variant (~1/2 length)

Built **SLM Forge** to score small local models on real agent stages — not chat fluency.

First $0 Mac Mini run against **Argus** (self-healing E2E) found two product bugs: prompt/runtime assertion mismatch (unknown checks pass silently) and healer crashes on bad model JSON.

Metric that matters: **false-heal rate**. Rankings wait until the case count and repeats are honest.

Evidence pack in the repo (link in comments).

#AIQuality #SDET #LLMOps

---

## Comment to pin under the post

Evidence pack (findings, Argus source links, caveats, reproduce pointers):  
`<paste evidence-pack URL after merge>`

Full run tables:  
`https://github.com/abhi41289/SLMForge/blob/main/docs/results/2026-11-30-first-live-run.md`

---

## What not to claim in the post

- Do **not** say Argus bugs are “fixed upstream” until `Skopaq-AI/skopaq` merges the patches and Forge re-pins + re-runs.
- Do **not** say a model “wins” or quote false-heal % as statistically tight — n is small; say “findings, not rankings.”
- Do **not** imply client/BFSI data was used — fixtures are synthetic/public only.

## After you post

1. Paste the public LinkedIn URL into `docs/progress.md` under Done log (one line).  
2. Keep this draft file; add a “Posted: \<date\> · \<url\>” line at the top when done.  
3. When the patched Argus before/after run lands, post a short follow-up linking both evidence packs.
