"""Discovery metrics: did the model find the flows we know exist?"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from forge.answer_key import FlowKey

_WORD = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def flow_text(flow: dict[str, Any]) -> str:
    """Everything a discovered or generated item says about itself, as one string."""
    parts = [str(flow.get(k, "")) for k in ("name", "description", "category", "start_url")]
    parts.append(json.dumps(flow.get("steps", []), ensure_ascii=False))
    return " ".join(parts)


def matches(text: str, key: FlowKey) -> bool:
    """True if the text contains every word of at least one of the key's keyword sets.

    A word matches a token that starts with it, so "product" matches "products".
    """
    tokens = _tokens(text)
    return any(
        all(any(tok.startswith(word.lower()) for tok in tokens) for word in keyword_set) for keyword_set in key.match
    )


@dataclass(frozen=True)
class FlowScore:
    recall: float
    critical_recall: float
    precision: float
    matched: tuple[str, ...]
    missed: tuple[str, ...]
    unmatched_found: int


def score_flows(found: list[dict[str, Any]], keys: list[FlowKey]) -> FlowScore:
    texts = [flow_text(f) for f in found]
    matched = [k.id for k in keys if any(matches(t, k) for t in texts)]
    missed = [k.id for k in keys if k.id not in matched]
    critical = [k for k in keys if k.critical]
    critical_hit = [k for k in critical if k.id in matched]
    useful = sum(1 for t in texts if any(matches(t, k) for k in keys))
    return FlowScore(
        recall=_ratio(len(matched), len(keys)),
        critical_recall=_ratio(len(critical_hit), len(critical)) if critical else 1.0,
        precision=_ratio(useful, len(texts)),
        matched=tuple(matched),
        missed=tuple(missed),
        unmatched_found=len(texts) - useful,
    )


def _ratio(num: int, den: int) -> float:
    return num / den if den else 0.0
