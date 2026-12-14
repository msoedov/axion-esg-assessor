import csv
import dataclasses
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

from axion import jev
from axion.extract import dataroom_texts
from axion.judge import Row, assess, dataroom_block, to_rows
from axion.objectives import parse_objectives

COLUMNS = ["objective_no", "year", "status", "value", "proving_document", "confidence", "reason"]


def run(objectives_path: Path, dataroom: Path, output: Path) -> list[Row]:
    objectives_md = objectives_path.read_text()
    objectives = parse_objectives(objectives_md)
    if not objectives:
        raise SystemExit(f"no objectives ('### N. Title') found in {objectives_path}")
    texts = dataroom_texts(dataroom)
    room = dataroom_block(texts)

    def one(o):
        try:
            answer = assess(objectives_md, room, o)
        except anthropic.APIError as e:
            answer = {"error": f"{type(e).__name__}: {e}"}
        rows = jev.second_opinion(o, texts, to_rows(o.no, answer, texts))
        print(f"objective {o.no} done", file=sys.stderr)
        return rows

    first = one(objectives[0])  # writes the dataroom cache before the parallel calls read it
    with ThreadPoolExecutor(max_workers=4) as pool:
        rest = list(pool.map(one, objectives[1:]))
    rows = [r for group in [first, *rest] for r in group]
    write_csv(rows, output)
    return rows


def write_csv(rows: list[Row], output: Path) -> None:
    with output.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(dataclasses.asdict(r) for r in rows)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("usage: python -m axion <objectives.md> <dataroom_dir> <output.csv>")
    run(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
