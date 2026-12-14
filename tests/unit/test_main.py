import csv

from inline_snapshot import snapshot

from axion.__main__ import write_csv
from axion.judge import Row


def test_write_csv_columns_and_quoting(tmp_path):
    out = tmp_path / "o.csv"
    write_csv([Row(1, 2024, "not met", 'a, "b"', "x.pdf; y.xlsx", 0.9, "r\nr")], out)
    assert list(csv.reader(out.open())) == snapshot([['objective_no', 'year', 'status', 'value', 'proving_document', 'confidence', 'reason'], ['1', '2024', 'not met', 'a, "b"', 'x.pdf; y.xlsx', '0.9', """\
r
r\
"""]])
