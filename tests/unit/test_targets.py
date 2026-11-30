from pathlib import Path

from typer.testing import CliRunner

from forge.cli import app
from forge.targets import load_target

ROOT = Path(__file__).resolve().parents[2]


def test_argus_target_is_valid() -> None:
    target = load_target(ROOT / "targets/argus/target.yaml")
    assert target.name == "argus"
    assert {s.name for s in target.stages} == {"discover", "generate", "heal"}


def test_cli_validate() -> None:
    result = CliRunner().invoke(app, ["target", "validate", str(ROOT / "targets/argus/target.yaml")])
    assert result.exit_code == 0
    assert "ok: argus" in result.output


def test_core_names_no_target() -> None:
    for path in (ROOT / "src/forge").rglob("*.py"):
        text = path.read_text(encoding="utf-8").lower()
        assert "argus" not in text and "bfsi" not in text, path
