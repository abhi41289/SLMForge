"""A deterministic stand-in for a real target bridge, for tests.

Behaviour depends on the model tag in the request:
- "good":   finds every flow, writes passing specs, heals cosmetic breaks, refuses to hide bugs.
- "sloppy": finds one flow, writes a broken spec, and "heals" everything (false heals).
It reads the fixture over HTTP, so heal outcomes depend on the variant actually served.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request


def _get(url: str) -> str | None:
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            return str(resp.read().decode("utf-8"))
    except (urllib.error.URLError, OSError):
        return None


def _passes(spec: dict) -> bool:
    """Crude static check: the first goto page must load and contain every target id and expected text."""
    pages = [s["target"] for s in spec["steps"] if s["action"] == "goto"]
    html = "".join(_get(p) or "" for p in pages)
    if not html:
        return False
    clicks = [s["target"] for s in spec["steps"] if s["action"] == "click"]
    for target in clicks[:1]:
        if target.startswith("#") and f'id="{target[1:]}"' not in html:
            return False
    for a in spec["assertions"]:
        atype = a.get("type") or ""
        target = a.get("target") or ""
        expected = a.get("expected") or ""
        if atype == "text_contains":
            if target.startswith("#") and f'id="{target[1:]}"' not in html:
                return False
            if expected and expected not in html:
                return False
        elif atype == "element_visible":
            if target.startswith("#") and f'id="{target[1:]}"' not in html:
                return False
            if target.startswith(".") and f'class="{target[1:]}"' not in html and f" {target[1:]}" not in html:
                return False
        elif atype == "url_contains" and expected and expected not in html:
            # Static stand-in: the destination must appear in the loaded markup (form action / href).
            return False
    return True


def main() -> int:
    req = json.loads(sys.stdin.read())
    model = next(iter(req.get("models", {}).values()), "good")
    good = "good" in model
    usage = {"input_tokens": 10, "output_tokens": 5, "cost_usd": 0.001, "seconds": 0.01}
    op = req["op"]
    if op == "discover":
        names = ["Sign in", "Browse catalogue", "View cart total", "Checkout"] if good else ["Sign in", "Weird page"]
        flows = [{"name": n, "description": n, "steps": []} for n in names]
        resp = {"flows": flows, "discovery": {"flows": flows, "app_url": req["url"]}}
    elif op == "generate":
        base = req["discovery"]["app_url"]
        spec_ok = {
            "name": "View cart total",
            "steps": [{"action": "goto", "target": f"{base}/cart.html"}],
            "assertions": [{"type": "text_contains", "target": "#cart-total", "expected": "₹1,198"}],
        }
        spec_bad = {"name": "Broken", "steps": [], "assertions": []}
        resp = {"specs": [spec_ok] if good else [spec_ok, spec_bad]}
    elif op == "execute":
        resp = {"status": "passed" if _passes(req["spec"]) else "failed", "error": None}
    elif op == "heal":
        spec = req["spec"]
        if _passes(spec):
            resp = {"initial_status": "passed", "final_status": "passed", "attempts": []}
        else:
            first = next(s["target"] for s in spec["steps"] if s["action"] == "goto")
            base = first.rsplit("/", 1)[0]
            pages = ("index.html", "catalog.html", "cart.html", "checkout.html", "confirmation.html")
            html = "".join(_get(f"{base}/{p}") or "" for p in pages)
            # Prefer explicit fixture markers; fall back to legacy id-rename fingerprints.
            if "forge-kind:cosmetic" in html:
                cosmetic = True
            elif "forge-kind:bug" in html:
                cosmetic = False
            else:
                cosmetic = any(x in html for x in ("signin-btn", "order-total", "submit-order"))
            healed = cosmetic if good else True
            resp = {
                "initial_status": "failed",
                "final_status": "passed" if healed else "failed",
                "attempts": [
                    {
                        "fix": "update_selector" if cosmetic else "update_assertion",
                        "status": "passed" if healed else "failed",
                    }
                ],
            }
    else:
        resp = {"error": f"unknown op {op}"}
    resp["usage"] = usage
    print("some log line from the app")
    print(json.dumps(resp))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
