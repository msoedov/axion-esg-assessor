import pytest
from inline_snapshot import snapshot

from axion.jev import _apply
from axion.judge import Row


@pytest.mark.parametrize(
    "status, proving, by_doc, expected",
    [
        ("met", "a.pdf p1", {"a.pdf": 0.9, "b.pdf": 0.0}, snapshot(('met', 'why'))),
        ("met", "a.pdf; b.pdf", {"a.pdf": 0.1, "b.pdf": 0.15, "c.pdf": 0.99}, snapshot(('needs review', "Model said 'met' but Jev reads the cited documents as not showing it met (best P=0.15). why"))),
        ("met", "z.pdf", {"a.pdf": 0.1}, snapshot(('met', 'why'))),
        ("not met", "a.pdf", {"a.pdf": 0.1, "b.pdf": 0.95}, snapshot(('needs review', "Model said 'not met' but Jev reads b.pdf as showing it met (P=0.95). why"))),
        ("not met", "a.pdf", {"a.pdf": 0.5, "b.pdf": 0.89}, snapshot(('not met', 'why'))),
        ("met", "a.pdf", {}, snapshot(('met', 'why'))),
    ],
)
def test_apply(status, proving, by_doc, expected):
    row = Row(1, 2025, status, "", proving, 0.9, "why")
    _apply(row, by_doc)
    assert (row.status, row.reason) == expected
