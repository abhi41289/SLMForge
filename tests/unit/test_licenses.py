"""Every model tag declared in a target.yaml must appear in LICENSES.md (P0-7)."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
LICENSES = ROOT / "LICENSES.md"


def _model_tags_from_targets() -> set[str]:
    tags: set[str] = set()
    for path in (ROOT / "targets").glob("*/target.yaml"):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        slots = data.get("model_slots") or {}
        for slot in slots.values():
            if not isinstance(slot, dict):
                continue
            for tag in slot.get("candidates") or []:
                tags.add(str(tag))
    return tags


def test_every_target_model_tag_is_listed_in_licenses() -> None:
    text = LICENSES.read_text(encoding="utf-8")
    missing = sorted(tag for tag in _model_tags_from_targets() if f"`{tag}`" not in text)
    assert not missing, f"add these tags to LICENSES.md: {missing}"


def test_candidate_set_v1_tags_are_listed() -> None:
    """evaluation-rigor candidate set (without ollama/ prefix) must have a matching row."""
    rigor = (ROOT / "docs/design/evaluation-rigor.md").read_text(encoding="utf-8")
    # Rows like `| `qwen2.5:3b` |`
    names = set(re.findall(r"\|\s*`([a-z0-9][a-z0-9._:-]+)`\s*\|", rigor))
    # Keep only plausible model tags from the candidate table section.
    candidates = {n for n in names if re.match(r"^[a-z0-9].*:\d|^phi|^gemma|^qwen|^llama", n)}
    text = LICENSES.read_text(encoding="utf-8")
    missing = sorted(n for n in candidates if f"`ollama/{n}`" not in text and f"`{n}`" not in text)
    assert candidates, "expected to find candidate model tags in evaluation-rigor.md"
    assert not missing, f"candidate tags missing from LICENSES.md: {missing}"
