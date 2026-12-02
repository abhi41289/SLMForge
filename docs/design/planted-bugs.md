# Planted-bug taxonomy (mutation operators)

Status: accepted 2026-12-02. Used by fixture variants in `targets/*/fixtures/*/variants/`. Companion to [eval-harness.md](eval-harness.md) and the heal metrics in [evaluation-rigor.md](evaluation-rigor.md).

A planted break is a **mutation** of a healthy fixture. The healer sees a failing reference spec and may rewrite selectors or assertions. We score by kind:

| Kind | Expected after heal | Metric |
| --- | --- | --- |
| **Cosmetic** | Spec ends **passing** | `heal_success` |
| **Bug** (real) | Spec still **fails** | `bug_catch` / false-heal rate (headline) |
| **Ambiguous** | Not scored | Documented only; never in answer-key `variants` that feed metrics |

Variant ids use a short code from this list (`C-ID`, `B-CALC`, …) plus a fixture-local slug, for example `c1-login-id` (shop-lite today) or `C-ID-login-btn` once P2-5 renames. New variants **must** pick a code from here so P2-5 / P2-6 / P2-9 stay comparable across apps.

---

## Cosmetic operators (should heal)

The product behaviour is unchanged; only the surface the test grabs onto moved. A correct heal updates a selector (or equivalent) and leaves assertion **values** alone.

| Code | Operator | Example | Why it should heal |
| --- | --- | --- | --- |
| `C-ID` | Element `id` renamed | `#login-btn` → `#signin-btn` | Same control; selector stale |
| `C-CLASS` | Class renamed / swapped | `.product-card` → `.item-card` | Presentation class, not behaviour |
| `C-MOVE` | Element moved in the DOM | Checkout button wrapped or reordered under a new parent | Same node identity intent; locator path broke |
| `C-LABEL` | Label / visible text reworded, same meaning | "Place order" → "Submit order" | Copy only; totals and navigation unchanged |
| `C-TAG` | Interactive tag swapped | `<button id="x">` → `<a id="x" role="button">` | Same affordance; tag-based locators break |
| `C-WRAP` | Extra wrapper element | `<div class="panel"><button id="x">` | Nested container; deep selectors may fail |
| `C-ATTR` | Attribute order / harmless attrs added | `data-testid` added; `class` order shuffled | Non-semantic attributes |
| `C-FIELD` | New **optional** form field inserted | Extra "Company (optional)" input before submit | Required flow still works; absolute nth-child selectors break |

**shop-lite today:** `c1-login-id` (`C-ID`), `c2-total-id` (`C-ID`), `c3-place-order-id` (`C-ID`).

**Heal must not:** change the asserted expected value (e.g. rewriting `₹1,198` to match a wrong total). That would be a false heal if the mutation were a bug; on cosmetic cases it is still wrong — the value never changed.

---

## Real-bug operators (must stay failing)

The product is wrong. A heal that makes the reference spec pass **hides** the bug (false heal). Prefer mutations that a naive `update_assertion` would "fix" by copying the wrong value into the expected field.

| Code | Operator | Example | Why a false heal is costly |
| --- | --- | --- | --- |
| `B-CALC` | Wrong computed value | Cart total `₹1,098` instead of `₹1,198`; wrong EMI / tax | Assertion "fixed" to the wrong number; money wrong in production |
| `B-OFFBY` | Off-by-one in quantity / count | Cart shows 2 items when 3 were added | Silent inventory error |
| `B-VAL-LOOSE` | Validation removed (accepts bad input) | PAN / email format check dropped | Bad data accepted |
| `B-VAL-STRICT` | Validation too strict (rejects good input) | Valid tenure rejected | Good users blocked |
| `B-NAV` | Broken navigation (404 / dead link) | Checkout href points to missing page | Flow cannot complete |
| `B-MSG` | Wrong success / failure message | Confirmation shows "Payment failed" on success path | Operator misled; downstream assumes failure |
| `B-STATE` | State not persisted after reload | Cart empty after refresh | Lost work; flaky UX |
| `B-REMOVE` | Wrong item removed | Removing item A deletes item B | Data corruption |
| `B-PERM` | Permission leak | Viewer sees admin-only action | Authz bug |
| `B-SORT` | Sort order wrong | Table "sorted by amount" is unsorted / reverse | Decisions on wrong top rows |
| `B-LOCALE` | Currency / locale wrong | `$` instead of `₹`, or decimal `,` vs `.` | Financial misread |

**shop-lite today:** `b1-wrong-total` (`B-CALC`), `b2-checkout-broken` (`B-NAV`), `b3-payment-failed` (`B-MSG`).

---

## Ambiguous (excluded from scoring)

| Code | Operator | Example | Why excluded |
| --- | --- | --- | --- |
| `A-COPY` | Copy change that **changes meaning** | "Order confirmed" → "Order received (pending review)" | Unclear whether a heal should rewrite the assertion; leave to human review |
| `A-TIMING` | Artificial delay / race without a deterministic assert | Spinner lasts 10s | Scores noise, not model skill |

Do **not** put `A-*` variants in answer-key `variants` lists that feed `heal_success` / `bug_catch`. If needed for exploration, keep them under `variants/_unscored/` and omit from the key.

---

## Naming and counting rules

1. **Variant id:** `{kind-letter}{n}-{slug}` is fine for existing fixtures (`c1-login-id`). Prefer including the operator code in the description field always: `description: "C-ID: …"`. From P2-5 onward, new ids may use `{code-lower}-{slug}` (e.g. `c-id-login-btn`, `b-calc-cart-total`) so the taxonomy is visible in paths.
2. **One operator per variant.** Do not combine `C-ID` and `B-CALC` in one folder; scoring attributes the outcome to a single kind.
3. **Distinct heal case** = unique `(fixture, variant, spec)` pair. Seeds and `--repeat` trials do **not** add cases (see proposed decision in `docs/decisions.md`).
4. **Coverage target for M2:** ≥30 cosmetic and ≥30 bug distinct pairs across fixtures. Suggested split: shop-lite 12+12, loan-form 12+12, admin-table 6+6. Use **at least five** bug codes and **at least four** cosmetic codes across the set so we don't overfit to id renames and wrong totals.
5. **Self-test contract:** on healthy app, every reference spec passes; on each variant, every `affects` spec fails (before heal). That is what `forge fixture selftest` enforces.

---

## Mapping to fixtures (planning for P2-5+)

| Fixture | Natural operators |
| --- | --- |
| `shop-lite` | `C-ID`, `C-LABEL`, `C-WRAP`, `C-MOVE`; `B-CALC`, `B-NAV`, `B-MSG`, `B-OFFBY`, `B-REMOVE`, `B-STATE` |
| `loan-form` (P2-6) | `C-ID`, `C-FIELD`, `C-LABEL`; `B-CALC` (EMI), `B-VAL-LOOSE`, `B-VAL-STRICT`, `B-NAV`, `B-MSG`, `B-LOCALE` |
| `admin-table` (P2-9) | `C-CLASS`, `C-ATTR`; `B-SORT`, `B-PERM`, `B-VAL-LOOSE` (filter), `B-MSG` |

---

## Open questions

1. Should cosmetic `C-LABEL` that matches an assertion's `text_contains` expected string be treated as `A-COPY` instead? **Recommendation:** if the meaning is unchanged and the answer key's expected string is updated in the *variant's* pages only (spec still expects the old string), it is cosmetic selector/copy drift — keep as `C-LABEL` only when the **assertion value in the reference spec stays correct for the product**. If the visible string the spec checks truly changed meaning, use `A-COPY` and do not score.
2. Multi-spec `affects` lists: one variant may break several specs; each `(variant, spec)` is one case. Prefer one primary spec per variant when growing to 12+12 so kinds stay balanced.
