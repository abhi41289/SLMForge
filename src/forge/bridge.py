"""Client for a target's bridge: one JSON request on stdin, one JSON response on stdout."""

from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from forge.targets import Bridge


class BridgeError(RuntimeError):
    """A bridge command failed. ``seconds`` is the wall time already spent."""

    def __init__(self, message: str, *, seconds: float = 0.0) -> None:
        super().__init__(message)
        self.seconds = seconds


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    seconds: float = 0.0

    @classmethod
    def from_response(cls, data: dict[str, Any], wall_seconds: float) -> Usage:
        raw = data.get("usage") or {}
        return cls(
            input_tokens=int(raw.get("input_tokens", 0)),
            output_tokens=int(raw.get("output_tokens", 0)),
            cost_usd=float(raw.get("cost_usd", 0.0)),
            seconds=float(raw.get("seconds", wall_seconds)),
        )

    def as_dict(self) -> dict[str, float | int]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cost_usd": round(self.cost_usd, 6),
            "seconds": round(self.seconds, 3),
        }


@dataclass
class BridgeClient:
    config: Bridge
    cwd: Path
    spent_usd: float = field(default=0.0, init=False)

    def setup(self) -> None:
        for cmd in self.config.setup:
            proc = subprocess.run(cmd, cwd=self.cwd, capture_output=True, text=True, check=False)
            if proc.returncode != 0:
                raise BridgeError(f"setup {' '.join(cmd)} failed: {proc.stderr.strip()[:500]}")

    def call(self, request: dict[str, Any]) -> tuple[dict[str, Any], Usage]:
        start = time.monotonic()
        try:
            proc = subprocess.run(
                self.config.command,
                cwd=self.cwd,
                input=json.dumps(request),
                capture_output=True,
                text=True,
                timeout=self.config.timeout_s,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise BridgeError(
                f"{request.get('op')} timed out after {self.config.timeout_s}s",
                seconds=time.monotonic() - start,
            ) from exc
        wall = time.monotonic() - start
        if proc.returncode != 0:
            raise BridgeError(
                f"{request.get('op')} exited {proc.returncode}: {proc.stderr.strip()[-500:]}",
                seconds=wall,
            )
        try:
            data = json.loads(_last_json_line(proc.stdout))
        except (ValueError, IndexError) as exc:
            raise BridgeError(f"{request.get('op')} returned no JSON: {proc.stdout[-300:]!r}", seconds=wall) from exc
        if not isinstance(data, dict):
            raise BridgeError(
                f"{request.get('op')} returned {type(data).__name__}, expected object",
                seconds=wall,
            )
        usage = Usage.from_response(data, wall)
        self.spent_usd += usage.cost_usd  # count spend before raising, so failed calls stay in the budget
        if data.get("error") and request.get("op") != "execute":
            raise BridgeError(f"{request.get('op')}: {data['error']}", seconds=wall)
        return data, usage


def _last_json_line(stdout: str) -> str:
    """Bridges may log to stdout; the response is the last line that parses as JSON."""
    for line in reversed(stdout.strip().splitlines()):
        line = line.strip()
        if line.startswith("{"):
            json.loads(line)
            return line
    raise ValueError("no JSON line")
