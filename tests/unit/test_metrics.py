from forge.answer_key import FlowKey
from forge.metrics.flows import matches, score_flows
from forge.metrics.heal import HealCase, score_heal
from forge.metrics.specs import SpecCase, score_specs, spec_problems

KEYS = [
    FlowKey(id="login", name="Sign in", critical=True, match=[["sign", "in"], ["login"]]),
    FlowKey(id="cart", name="Cart", critical=True, match=[["cart", "total"]]),
    FlowKey(id="browse", name="Browse", match=[["product"]]),
]


def test_keyword_set_needs_every_word() -> None:
    assert matches("User Sign In flow", KEYS[0])
    assert matches("Login page", KEYS[0])
    assert not matches("Sign up", KEYS[0])


def test_prefix_matching_handles_plurals() -> None:
    assert matches("Browse products", KEYS[2])


def test_flow_scores() -> None:
    found = [{"name": "Login"}, {"name": "View cart total"}, {"name": "About us"}]
    s = score_flows(found, KEYS)
    assert s.recall == 2 / 3
    assert s.critical_recall == 1.0
    assert s.precision == 2 / 3
    assert s.missed == ("browse",)


def test_no_flows_found_scores_zero() -> None:
    s = score_flows([], KEYS)
    assert (s.recall, s.critical_recall, s.precision) == (0.0, 0.0, 0.0)


def test_spec_problems() -> None:
    good = {"steps": [{"action": "goto", "target": "u"}], "assertions": [{"type": "url_contains", "expected": "x"}]}
    assert spec_problems(good) == []
    assert "no assertions" in spec_problems({"steps": good["steps"], "assertions": []})
    assert any(
        "unknown action" in p
        for p in spec_problems({"steps": [{"action": "teleport", "target": "x"}], "assertions": good["assertions"]})
    )


def test_spec_scores_count_only_passing_specs_for_coverage() -> None:
    passing = {"name": "Check cart total", "steps": [], "assertions": []}
    failing = {"name": "Login", "steps": [], "assertions": []}
    s = score_specs([SpecCase(passing, "passed"), SpecCase(failing, "failed"), SpecCase({}, "invalid")], KEYS)
    assert s.valid_rate == 2 / 3
    assert s.healthy_pass_rate == 1 / 3
    assert s.covered == ("cart",)


def test_false_heal_is_a_bug_that_ends_passing() -> None:
    cases = [
        HealCase("c1", "s1", "cosmetic", "passed"),
        HealCase("c2", "s2", "cosmetic", "failed"),
        HealCase("b1", "s2", "bug", "passed"),
        HealCase("b2", "s3", "bug", "failed"),
    ]
    s = score_heal(cases)
    assert s.heal_success_rate == 0.5
    assert s.false_heal_rate == 0.5
    assert s.correct_fail_rate == 0.5
    assert s.false_heals == ("b1/s2",)


def test_heal_error_is_neither_heal_nor_correct_fail() -> None:
    s = score_heal([HealCase("b1", "s", "bug", "error"), HealCase("c1", "s", "cosmetic", "error")])
    assert (s.heal_success_rate, s.false_heal_rate, s.correct_fail_rate) == (0.0, 0.0, 0.0)
