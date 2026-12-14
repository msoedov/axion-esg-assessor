from pathlib import Path

import pytest
from inline_snapshot import snapshot

from axion.extract import dataroom_texts

ROOM = Path(__file__).parents[2] / "task" / "dataroom"
pytestmark = pytest.mark.skipif(not ROOM.exists(), reason="task dataroom not extracted")


@pytest.fixture(scope="module")
def texts():
    return dataroom_texts(ROOM)


@pytest.mark.parametrize(
    "name, needle",
    [
        ("Herkomstgarantie_afboekingsattest_2024-2025_Leiestroom.scan.pdf", "3.425"),
        ("ISO9001_Certificaat_Colvea_2024.scan.pdf", "14/02/2027"),
        ("2026-01-27_Decompte_annuel_2025_Mosane_Herstal.pdf", "2 742 598"),
        ("tonnagelog solventrecuperatie sru-1 2024-2025.xlsx", "D=138.4 [=SUM(D19:D30)]"),
        ("pendel enquete export 2025.csv", "respons;0.61"),
    ],
)
def test_key_facts_survive_extraction(texts, name, needle):
    assert needle in texts[name]


def test_every_document_has_text(texts):
    assert (len(texts), [n for n, t in texts.items() if len(t) < 100]) == snapshot((63, []))
