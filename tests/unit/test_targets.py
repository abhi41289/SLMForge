from typer.testing import CliRunner

from forge.cli import app, heal_case_status
from forge.targets import load_target
from tests.conftest import ARGUS, ROOT


def test_argus_target_is_valid() -> None:
    target = load_target(ARGUS / "target.yaml")
    assert {s.name for s in target.stages} == {"discover", "generate", "heal"}
    assert target.models_env("m") == {"SKOPAQ_FAST_MODEL": "m", "SKOPAQ_MODEL": "m", "SKOPAQ_PREMIUM_MODEL": "m"}


def test_cli_validate() -> None:
    result = CliRunner().invoke(app, ["target", "validate", str(ARGUS)])
    assert result.exit_code == 0, result.output
    assert "ok: argus" in result.output
    assert "shop-lite v1" in result.output
    assert "heal cases: 3 cosmetic, 3 bug (insufficient; need 30 + 30)" in result.output


def test_a_zero_minimum_does_not_fail_the_other_kind() -> None:
    assert heal_case_status(30, 3, 30, 0) == "ok"
    assert heal_case_status(3, 3, 30, 30).startswith("insufficient")


def test_core_names_no_target_or_domain() -> None:
    for path in (ROOT / "src/forge").rglob("*.py"):
        text = path.read_text(encoding="utf-8").lower()
        for word in ("argus", "skopaq", "bfsi"):
            assert word not in text, f"{path} mentions {word}"
