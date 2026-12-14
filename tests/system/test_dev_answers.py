import csv
import os
from pathlib import Path

import pytest
from inline_snapshot import snapshot

from axion.__main__ import run

TASK = Path(__file__).parents[2] / "task"
pytestmark = pytest.mark.skipif(
    not (TASK.exists() and os.environ.get("AXION_SYSTEM_TEST")), reason="set AXION_SYSTEM_TEST=1 (calls the Claude API)"
)


def test_statuses_match_dev_answers(tmp_path):
    rows = run(TASK / "objectives.md", TASK / "dataroom", tmp_path / "out.csv")
    got = {(r.objective_no, r.year): r.status for r in rows}
    want = {(int(d["objective_no"]), int(d["year"])): d["status"] for d in csv.DictReader((TASK / "dev_answers.csv").open())}
    assert {k: got[k] for k in want} == want
    assert len(rows) == snapshot(20)
