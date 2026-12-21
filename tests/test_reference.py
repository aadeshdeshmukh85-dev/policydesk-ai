from pathlib import Path

import pytest

from app.config import Settings
from app.validation import CASES, check
from app.workflow import Assistant


@pytest.fixture(scope="module")
def reference():
    return Assistant(Settings(Path(".")))


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_reference(reference, case):
    result = check(reference, case)
    assert result["passed"], result


def test_coverage():
    assert len(CASES) == len({r["id"] for r in CASES}) == 50
    assert len({r["family"] for r in CASES}) == 5
