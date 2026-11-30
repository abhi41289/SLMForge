"""Score a collected Argus run with DeepEval.

    FORGE_RUN=results/<run_id> DEEPEVAL_TELEMETRY_OPT_OUT=YES \
        uv run --extra deepeval deepeval test run targets/argus/evals/test_deepeval.py

Each test case is one discovery, one generated spec or one heal attempt. The metrics read
the product outcome stored at collection time; no LLM judge is called.
"""

import os

import pytest

pytest.importorskip("deepeval")

from deepeval import assert_test  # noqa: E402

from forge.integrations.deepeval import load_test_cases, metrics_for  # noqa: E402

RUN = os.environ.get("FORGE_RUN", "")
CASES = load_test_cases(RUN, "targets/argus") if RUN else []


@pytest.mark.skipif(not RUN, reason="set FORGE_RUN=results/<run_id>")
@pytest.mark.parametrize("test_case", CASES, ids=lambda tc: tc.name)
def test_argus_case(test_case):  # type: ignore[no-untyped-def]
    assert_test(test_case, metrics_for(test_case))
