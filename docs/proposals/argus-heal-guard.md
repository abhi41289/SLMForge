# Proposal for Argus: guard `update_assertion` heals

**Status:** draft for Abhishek to post as a Skopaq-AI/skopaq issue.  
**Author context:** found by SLM Forge while scoring Argus’s heal stage (pin `03427e2`).  
**Related:** SLM Forge `docs/learnings.md` (2026-11-30: healer can turn a real bug into a pass); decisions log (“false heal the report leads with”).

---

## Title (suggested)

Never auto-apply `update_assertion` to the value a test was written to check

## Summary

Argus’s healer can apply an `update_assertion` fix that changes the **expected value** a test asserts. In an integration test with a canned LLM, that “healed” a planted wrong cart total (`₹1,198` → `₹1,098`): the app stayed wrong and the test went green. That is a **false heal** — the costliest failure mode for a self-healing E2E engine.

Cosmetic selector drift (`update_selector`, id/class renames) should still auto-heal. Assertion-**value** changes should not be silent.

## Evidence

1. Forge heal scoring uses hand-written reference specs against fixture variants with known kinds (`cosmetic` vs `bug`).
2. With a real Argus healer path and a canned model that proposes `update_assertion` to the wrong total, the healed spec **passes** on the buggy app.
3. First live run on 3B models produced **zero** false heals only because the healer mostly crashed or never applied a usable fix — not because assertion updates were guarded.

## Proposal

1. **Default:** do not auto-apply `update_assertion` (and similarly `update_test_data` when it changes an asserted expectation) when the fix rewrites the value the test was written to check.
2. **Instead:** mark the attempt `needs_review` (or equivalent) and leave the test failing until a human accepts the change.
3. **Escape hatch:** allow auto-apply only behind an explicit setting (e.g. `SKOPAQ_ALLOW_ASSERTION_VALUE_HEALS=1` / config flag), documented as unsafe for CI gating.
4. **Still auto-apply:** selector / locator fixes (`update_selector` and peers) that do not change expected assertion values.

## Acceptance criteria (for Argus)

- [ ] With the guard at default (off for value heals), the canned wrong-total case ends **failed**, with a `needs_review` (or similar) record — not a green heal.
- [ ] With the escape hatch enabled, the same case can still auto-apply (for Forge A/B policy runs).
- [ ] Cosmetic id-rename cases still heal under the default.
- [ ] Unit/integration tests cover both modes.

## How SLM Forge will use it

Once Argus ships the setting, Forge will run heal with the guard **on** and **off** as two policies (roadmap P3b-8 / policy rows) and report false-heal rate for each. Scores stay tied to the pinned Argus commit; we do not work around the bug in Forge scoring.

## Out of scope for this issue

- Softening Forge’s false-heal metric.
- Changing how Forge plants bugs (see `docs/design/planted-bugs.md`).
- The separate robustness fixes already drafted (`argus-fixes/0001`, `0002`: `url_matches`, healer crash on bad model enums).

## Suggested labels

`bug`, `heal`, `safety`, `needs-decision`
