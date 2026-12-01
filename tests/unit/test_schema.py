"""Result row and run manifest schema v1 (P1-2)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from forge.schema import SCHEMA_VERSION, normalize_row, validate_manifest, validate_row
from forge.store import RunStore

ROOT = Path(__file__).resolve().parents[2]
V0_ROWS = ROOT / "tests" / "fixtures" / "v0_row.jsonl"


def test_row_round_trip(tmp_path: Path) -> None:
    store = RunStore(tmp_path, "schema-rt")
    raw = {
        "model": "ollama/good",
        "fixture": "shop-lite",
        "stage": "discover",
        "case": "flows",
        "outcome": "ok",
        "detail": {"flows": [{"name": "browse"}]},
        "usage": {"input_tokens": 10, "output_tokens": 4, "cost_usd": 0.0, "seconds": 1.2},
        "at": "2026-12-01T00:00:00+00:00",
        "trial": 0,
    }
    store.append(raw)
    rows = store.rows()
    assert len(rows) == 1
    row = rows[0]
    assert row["schema_version"] == SCHEMA_VERSION
    assert row["trial"] == 0
    assert row["outcome"] == "ok"
    assert row["model"] == "ollama/good"
    assert row["detail"]["flows"][0]["name"] == "browse"


def test_reject_unknown_outcome() -> None:
    with pytest.raises(ValidationError, match="unknown outcome"):
        validate_row(
            {
                "model": "m",
                "fixture": "f",
                "stage": "heal",
                "case": "c",
                "outcome": "banana",
                "detail": {},
                "usage": {},
                "at": "2026-12-01T00:00:00+00:00",
            }
        )


def test_load_v0_rows_from_first_live_run_shape(tmp_path: Path) -> None:
    """Rows written before schema_version existed still load (trial defaults to 0)."""
    store = RunStore(tmp_path, "v0-run")
    store.dir.mkdir(parents=True, exist_ok=True)
    store.rows_path.write_text(V0_ROWS.read_text(encoding="utf-8"), encoding="utf-8")

    rows = store.rows()
    assert len(rows) == 2
    assert all(r["schema_version"] == 0 for r in rows)
    assert all(r["trial"] == 0 for r in rows)
    assert rows[0]["outcome"] == "ok"
    assert rows[1]["case"] == "b1-wrong-total/s-cart"

    # Direct normalize matches store load.
    import json

    first = normalize_row(json.loads(V0_ROWS.read_text(encoding="utf-8").splitlines()[0]))
    assert first["schema_version"] == 0
    assert first["trial"] == 0


def test_manifest_stamps_schema_version_and_runtime(tmp_path: Path) -> None:
    store = RunStore(tmp_path, "manifest-v1")
    store.write_manifest(
        {
            "started_at": "2026-12-01T00:00:00+00:00",
            "models": ["ollama/good"],
            "stages": ["discover"],
            "fixtures": {"shop-lite": {"hash": "abc"}},
            "seed": 0,
            "machine": {"os": "test"},
            "prompt_version": "03427e2",
        }
    )
    m = store.read_manifest()
    assert m["schema_version"] == SCHEMA_VERSION
    assert m["run_id"] == "manifest-v1"
    assert m["runtime"] == {"name": "unknown", "version": None}
    assert m["models_meta"] == {}
    assert m["prompt_version"] == "03427e2"


def test_validate_manifest_requires_run_id() -> None:
    with pytest.raises(ValidationError):
        validate_manifest({"forge_version": "0.1.0"})
