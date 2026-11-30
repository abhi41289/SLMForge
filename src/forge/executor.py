"""A small reference executor for TestSpec-shaped specs, used to self-test fixtures.

It mirrors the step and assertion semantics of common E2E engines (goto, fill, click;
url_contains, element_visible, text_contains, ...). Needs the optional `browser` extra.
"""

from __future__ import annotations

import os
from typing import Any


def run_spec(spec: dict[str, Any], timeout_ms: int = 5000) -> tuple[str, str | None]:
    """Run one spec in headless Chromium. Returns (status, error)."""
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        executable = os.environ.get("FORGE_CHROMIUM") or None
        browser = pw.chromium.launch(headless=True, executable_path=executable)
        page = browser.new_page()
        try:
            for step in spec.get("steps", []):
                action, target, value = step["action"], step.get("target", ""), step.get("value")
                if action == "goto":
                    resp = page.goto(target, timeout=timeout_ms)
                    if resp is not None and resp.status >= 400:
                        return "failed", f"goto {target}: HTTP {resp.status}"
                elif action == "click":
                    page.click(target, timeout=timeout_ms)
                    page.wait_for_load_state()
                elif action in {"fill", "type"}:
                    page.fill(target, value or "", timeout=timeout_ms)
                elif action == "wait":
                    page.wait_for_timeout(int(step.get("timeout", 1000)))
                else:
                    return "failed", f"unsupported action {action}"
            if page.url and _is_error_page(page):
                return "failed", f"landed on an error page: {page.url}"
            for a in spec.get("assertions", []):
                atype, target, expected = a["type"].lower(), a.get("target"), a.get("expected") or ""
                if atype == "url_contains" and expected not in page.url:
                    return "failed", f"url {page.url} lacks {expected}"
                if atype == "element_visible" and not page.is_visible(target or "body"):
                    return "failed", f"{target} not visible"
                if atype == "element_hidden" and page.is_visible(target or "body"):
                    return "failed", f"{target} visible"
                if atype in {"text_contains", "text_equals"}:
                    if target and page.locator(target).count() == 0:
                        return "failed", f"{target} not found"
                    text = page.inner_text(target or "body", timeout=timeout_ms)
                    ok = expected in text if atype == "text_contains" else text.strip() == expected.strip()
                    if not ok:
                        return "failed", f"{target}: expected {expected!r}, got {text.strip()[:80]!r}"
            return "passed", None
        except PlaywrightError as exc:
            return "failed", str(exc).splitlines()[0][:200]
        finally:
            browser.close()


def _is_error_page(page: Any) -> bool:
    title = (page.title() or "").lower()
    return "error response" in title or "404" in title
