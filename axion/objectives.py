import re
from dataclasses import dataclass

HEADING = re.compile(r"^###\s+(\d+)\.\s+(.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class Objective:
    no: int
    title: str
    text: str


def parse_objectives(markdown: str) -> list[Objective]:
    heads = list(HEADING.finditer(markdown))
    out = []
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(markdown)
        body = markdown[m.start() : end]
        body = re.split(r"^##\s", body, maxsplit=1, flags=re.MULTILINE)[0]
        out.append(Objective(int(m.group(1)), m.group(2), body.strip()))
    return out
