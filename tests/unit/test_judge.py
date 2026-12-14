import pytest
from inline_snapshot import snapshot

from axion.judge import quote_found, to_rows

TEXTS = {"report.pdf": "Total   renewable\nshare 24 %", "register.xlsx": "row 5: A=2024 | D=131.7 [=SUM(D5:D16)]"}


def r(year=2024, status="met", doc="report.pdf p1", conf=0.9, qdoc="report.pdf", quote="renewable share 24 %", kind="third_party"):
    return {
        "year": year, "status": status, "value": "v", "proving_document": doc, "quote_document": qdoc,
        "quote": quote, "evidence_kind": kind, "confidence": conf, "reason": "why",
    }


@pytest.mark.parametrize(
    "answer, expected",
    [
        ({"rows": [r(2024), r(2025, "not met")]}, snapshot([(2024, 'met', 0.9, 'why'), (2025, 'not met', 0.9, 'why')])),
        ({"rows": [r(2024)]}, snapshot([(2024, 'met', 0.9, 'why'), (2025, 'needs review', 0.0, 'No assessment returned (year missing).')])),
        ({"rows": [r(2024, doc="other.pdf"), r(2025, doc="")]}, snapshot([(2024, 'needs review', 0.9, "Model said 'met' but the cited proving document is not in the dataroom. why"), (2025, 'needs review', 0.9, "Model said 'met' but the cited proving document is not in the dataroom. why")])),
        ({"rows": [r(2024, quote="share 50 %"), r(2025, qdoc="other.pdf")]}, snapshot([(2024, 'needs review', 0.9, "Model said 'met' but its quote was not found in report.pdf. why"), (2025, 'needs review', 0.9, "Model said 'met' but its quote was not found in other.pdf. why")])),
        ({"rows": [r(2024, kind="self_declared"), r(2025, "not met", kind="self_declared")]}, snapshot([(2024, 'needs review', 0.9, "Model said 'met' but its only proof is the company's own statement. why"), (2025, 'not met', 0.9, 'why')])),
        ({"rows": [r(2024, conf=0.4), r(2025, "needs review", conf=0.1, quote="")]}, snapshot([(2024, 'needs review', 0.4, "Model said 'met' but confidence below 0.6. why"), (2025, 'needs review', 0.1, 'why')])),
        ({"rows": [r(2024, conf=1.7), r(2025, conf=-1)]}, snapshot([(2024, 'met', 1.0, 'why'), (2025, 'needs review', 0.0, "Model said 'met' but confidence below 0.6. why")])),
        ({"error": "stop_reason refusal"}, snapshot([(2024, 'needs review', 0.0, 'No assessment returned (stop_reason refusal).'), (2025, 'needs review', 0.0, 'No assessment returned (stop_reason refusal).')])),
    ],
)
def test_to_rows(answer, expected):
    assert [(x.year, x.status, x.confidence, x.reason) for x in to_rows(3, answer, TEXTS)] == expected


@pytest.mark.parametrize(
    "quote, text, expected",
    [
        ("D=131.7 [=SUM(D5:D16)]", TEXTS["register.xlsx"], True),
        ("total RENEWABLE share", TEXTS["report.pdf"], True),
        ("131,7", TEXTS["register.xlsx"], False),
        ("  ", TEXTS["report.pdf"], False),
        ("24", TEXTS["report.pdf"], False),
    ],
)
def test_quote_found(quote, text, expected):
    assert quote_found(quote, text) is expected
