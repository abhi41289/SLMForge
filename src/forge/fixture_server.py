"""Serve a fixture app, healthy or with one planted variant overlaid."""

from __future__ import annotations

import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import TracebackType
from typing import Any


class _OverlayHandler(SimpleHTTPRequestHandler):
    """Serves files from the variant directory first, then from site/."""

    def __init__(self, *args: Any, roots: list[Path], **kwargs: Any) -> None:
        self._roots = [r.resolve() for r in roots]
        super().__init__(*args, directory=str(self._roots[-1]), **kwargs)

    def translate_path(self, path: str) -> str:
        default = Path(super().translate_path(path))
        relative = default.relative_to(self._roots[-1])
        for root in self._roots:
            candidate = root / relative
            if candidate.exists():
                return str(candidate)
        return str(default)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


class FixtureServer:
    """Context manager: `with FixtureServer(dir, variant="c1") as srv: srv.url`."""

    def __init__(self, fixture_dir: Path, variant: str | None = None, host: str = "0.0.0.0", port: int = 0) -> None:
        site = fixture_dir / "site"
        roots = [site]
        if variant:
            overlay = fixture_dir / "variants" / variant
            if not overlay.is_dir():
                raise FileNotFoundError(f"no variant {variant} in {fixture_dir}")
            roots = [overlay, site]
        handler = partial(_OverlayHandler, roots=roots)
        self._server = ThreadingHTTPServer((host, port), handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def port(self) -> int:
        return int(self._server.server_address[1])

    def url(self, host: str = "127.0.0.1") -> str:
        return f"http://{host}:{self.port}"

    def __enter__(self) -> FixtureServer:
        self._thread.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)
