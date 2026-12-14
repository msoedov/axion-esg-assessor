import datetime

import openpyxl
from inline_snapshot import snapshot

from axion.extract import _squeeze, _xlsx, dataroom_texts


def test_xlsx_renders_values_formulas_dates_and_hidden_sheets(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Data"
    ws.append(["Jaar", "t", None, datetime.datetime(2025, 2, 11)])
    ws.append([2024, 12.3])
    ws["C2"] = "=B2*2"
    wb.create_sheet("Old").sheet_state = "hidden"
    wb.save(tmp_path / "a.xlsx")
    # openpyxl writes no cached values, so formula cells read back as empty values
    assert _xlsx(tmp_path / "a.xlsx") == snapshot("""\
## sheet Data
row 1: A=Jaar | B=t | D=2025-02-11
row 2: A=2024 | B=12.3 | C= [=B2*2]
## sheet Old (hidden)\
""")


def test_squeeze_collapses_layout_whitespace():
    assert _squeeze("a      b\t\tc   \n\n   \nd") == snapshot("""\
a  b  c
d\
""")


def test_dataroom_texts_skips_unsupported_and_reads_nested(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "x.csv").write_text("a;b\n1;2\n")
    (tmp_path / "img.png").write_bytes(b"\x89PNG")
    assert dataroom_texts(tmp_path) == snapshot({'sub/x.csv': """\
a;b
1;2
"""})
