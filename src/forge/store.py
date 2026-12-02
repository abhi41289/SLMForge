"""Results on disk: results/<run_id>/manifest.json and rows.jsonl.

Rows and manifests are validated against ``forge.schema`` (v1) on write.
Legacy v0 rows (no ``schema_version``) still load via ``normalize_row``.
"""

from __future__ import annotations

import json
import os
import platform
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import forge
from forge.schema import normalize_manifest, normalize_row, validate_manifest, validate_row


def new_run_id() -> str:
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    return f"{stamp}-{uuid.uuid4().hex[:6]}"


def machine_info() -> dict[str, Any]:
    info: dict[str, Any] = {
        "os": platform.platform(),
        "python": platform.python_version(),
        "cpu": platform.processor() or platform.machine(),
        "cpu_count": os.cpu_count(),
    }
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        info["ram_gb"] = round(pages * page_size / 1024**3, 1)
    except (ValueError, OSError, AttributeError):
        pass
    return info


@dataclass
class RunStore:
    root: Path
    run_id: str

    @property
    def dir(self) -> Path:
        return self.root / self.run_id

    @property
    def manifest_path(self) -> Path:
        return self.dir / "manifest.json"

    @property
    def rows_path(self) -> Path:
        return self.dir / "rows.jsonl"

    def write_manifest(self, manifest: dict[str, Any]) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        data = {"run_id": self.run_id, "forge_version": forge.__version__, **manifest}
        validated = validate_manifest(data)
        self.manifest_path.write_text(json.dumps(validated, indent=2, ensure_ascii=False) + "\n")

    def update_manifest(self, **fields: Any) -> None:
        manifest = self.read_manifest()
        manifest.update(fields)
        self.write_manifest(manifest)

    def read_manifest(self) -> dict[str, Any]:
        data: dict[str, Any] = json.loads(self.manifest_path.read_text())
        return normalize_manifest(data)

    def append(self, row: dict[str, Any]) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        validated = validate_row(row)
        with self.rows_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(validated, ensure_ascii=False) + "\n")

    def rows(self) -> list[dict[str, Any]]:
        if not self.rows_path.exists():
            return []
        return [normalize_row(json.loads(line)) for line in self.rows_path.read_text().splitlines() if line.strip()]

    def done_keys(self) -> set[tuple[str, str, str, str, int]]:
        """Keys of rows already written, so an interrupted run can resume. Errors are retried.

        Key is ``(model, fixture, stage, case, trial)``. v0 rows without ``trial`` count as trial 0.
        """
        return {
            (r["model"], r["fixture"], r["stage"], r["case"], int(r.get("trial", 0)))
            for r in self.rows()
            if r["outcome"] != "error"
        }

    @staticmethod
    def latest(root: Path) -> str:
        runs = sorted(p.name for p in root.iterdir() if (p / "manifest.json").exists())
        if not runs:
            raise FileNotFoundError(f"no runs in {root}")
        return runs[-1]
