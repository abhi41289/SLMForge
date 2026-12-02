from pathlib import Path

import pytest
from pydantic import ValidationError

from forge.answer_key import AnswerKey, fixture_hash, load_answer_key
from tests.conftest import ARGUS, SHOP


def test_shop_lite_key_loads() -> None:
    key = load_answer_key(SHOP)
    assert {v.kind for v in key.variants} == {"cosmetic", "bug"}
    assert sum(v.kind == "bug" for v in key.variants) == 12
    assert sum(v.kind == "cosmetic" for v in key.variants) == 12


def test_shop_lite_heal_pairs_meet_twelve() -> None:
    """P2-5: count distinct (variant, spec) pairs per kind."""
    key = load_answer_key(SHOP)
    assert key.version == 2
    cosmetic = sum(len(v.affects) for v in key.variants if v.kind == "cosmetic")
    bug = sum(len(v.affects) for v in key.variants if v.kind == "bug")
    assert cosmetic >= 12 and bug >= 12
    bug_codes = {(v.description or "").split(":")[0] for v in key.variants if v.kind == "bug"}
    assert len(bug_codes) >= 5


def test_render_fills_base_url() -> None:
    spec = load_answer_key(SHOP).spec("s-login").render("http://h:1")
    assert spec["steps"][0]["target"] == "http://h:1/index.html"
    assert "flow" not in spec


def test_variant_must_name_known_spec() -> None:
    with pytest.raises(ValidationError):
        AnswerKey.model_validate(
            {
                "fixture": "x",
                "version": 1,
                "flows": [{"id": "f", "name": "f", "match": [["a"]]}],
                "variants": [{"id": "v", "kind": "bug", "description": "", "affects": ["nope"]}],
            }
        )


def test_hash_is_stable_and_content_sensitive(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("one")
    first = fixture_hash(tmp_path)
    assert fixture_hash(tmp_path) == first
    (tmp_path / "a.txt").write_text("two")
    assert fixture_hash(tmp_path) != first


def test_todomvc_is_external() -> None:
    key = load_answer_key(ARGUS / "fixtures" / "todomvc")
    assert key.url and not key.variants
