import json
import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import anthropic

from axion.objectives import Objective

MODEL = "claude-opus-5-5"
CODEX_MODEL = "gpt-6-luna"
YEARS = (2024, 2025)
STATUSES = ("met", "not met", "needs review")
REVIEW_BELOW = 0.6
EVIDENCE_KINDS = ("third_party", "primary_record", "self_declared")

INSTRUCTIONS = """You are an ESG analyst at a private equity fund. You decide, for one sustainability objective and each data year, whether a portfolio company meets it, using only the documents in its dataroom below. An expert reviews only the rows you mark "needs review", so a wrong "met" or "not met" is worse than handing a row over.

How to weigh evidence:
- Primary evidence decides: invoices and supplier settlements, registers and logs, registry or certificate statements, signed calculations, minutes, third-party reports about the company. The company's own answers (data returns, questionnaires, fact sheets, self-assessments, draft memoranda) are claims. When a claim and a primary document disagree, the document wins. The same claim repeated in several company files is not corroboration: trace every figure to its source.
- Only the company and the entities it consolidates count. Reports of other companies (peers, competitors, customers) say nothing about this company.
- Quotations, proposals, plans, roadmaps and targets describe the future. They do not show that something happened in the data year.
- Respect the reading date and every deadline in the objective. A document dated after a deadline cannot prove the deadline was met, and a promise to meet it is not evidence.
- Read what a document actually covers, not its label: a tariff or product name, a survey title, a policy's claims about itself. Check the scope and exclusions a document states (definitions sheets, footnotes, "excluded" populations) against the population the objective requires. Implied acceptance is not a signature. A single-topic survey is not a general survey.
- Documents mix languages (English, Dutch, French, German) and number formats ("2.620" can mean 2,620; "2 742 598"; "0,02"). Normalise units (kWh vs MWh, tonnes vs euros, gross vs net) before comparing. Recompute ratios yourself from source values. Spreadsheet cells show the cached value with the formula in brackets.
- Scanned documents were OCR'd; read their numbers with care.

How to decide:
- "met": primary evidence shows the condition met for that year.
- "not met": the evidence shows it was not met, or the evidence the objective requires does not exist in the dataroom (a missing answer counts as not met).
- "needs review": evidence covers only part of the condition (for example a register that excludes a population the objective names), the deciding figure is an estimate close to the threshold, documents conflict in a way you cannot resolve, or the verdict turns on an interpretation the objective text does not settle.

Write for each year:
- value: the measured value or deciding fact, with the arithmetic when you computed it.
- proving_document: exact file names from the dataroom, separated by "; ", each with a locator (page, sheet, row) where useful. When the objective fails for lack of evidence, name the document that shows the gap or the answer you rejected.
- quote_document: the one file, of those in proving_document, that the quote comes from, named exactly as in the dataroom.
- quote: the words in quote_document that decide the row, copied character for character from the text given above (cell letters, bars and spacing included), short but holding the deciding number or statement. Code checks that the quote is in that document; a row whose quote is not found goes to an expert.
- evidence_kind: what quote_document is: "third_party" (issued by someone outside the company: supplier statements, certificates, auditors, authorities), "primary_record" (the company's own operational records: registers, logs, payroll, signed calculations, minutes) or "self_declared" (the company describing itself: questionnaires, data returns, fact sheets, policies, plans, drafts). A self-declared document can support "not met" but never "met" on its own.
- confidence: 0 to 1, your probability that the status is right.
- reason: one to three sentences: what decided it, and any claim you overrode and why."""

SCHEMA = {
    "type": "object",
    "properties": {
        "rows": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "year": {"type": "integer", "enum": list(YEARS)},
                    "status": {"type": "string", "enum": list(STATUSES)},
                    "value": {"type": "string"},
                    "proving_document": {"type": "string"},
                    "quote_document": {"type": "string"},
                    "quote": {"type": "string"},
                    "evidence_kind": {"type": "string", "enum": list(EVIDENCE_KINDS)},
                    "confidence": {"type": "number"},
                    "reason": {"type": "string"},
                },
                "required": [
                    "year", "status", "value", "proving_document", "quote_document", "quote", "evidence_kind", "confidence", "reason",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["rows"],
    "additionalProperties": False,
}


@dataclass
class Row:
    objective_no: int
    year: int
    status: str
    value: str
    proving_document: str
    confidence: float
    reason: str


def dataroom_block(texts: dict[str, str]) -> str:
    docs = "\n\n".join(f'<document name="{name}">\n{text}\n</document>' for name, text in texts.items())
    return f"<dataroom>\n{docs}\n</dataroom>"


def _question(objectives_md: str, objective: Objective) -> str:
    return (
        f"<objectives_file>\n{objectives_md}\n</objectives_file>\n\n"
        f"Assess objective {objective.no} ({objective.title}) for the data years {YEARS[0]} and {YEARS[1]}."
    )


def assess(objectives_md: str, room: str, objective: Objective) -> dict:
    if os.environ.get("ANTHROPIC_API_KEY"):
        return assess_claude(anthropic.Anthropic(), objectives_md, room, objective)
    return assess_codex(objectives_md, room, objective)


def assess_codex(objectives_md: str, room: str, objective: Objective) -> dict:
    prompt = (
        f"{INSTRUCTIONS}\n\nAll documents are in this prompt. Do not run commands or read files.\n\n"
        f"{room}\n\n{_question(objectives_md, objective)}"
    )
    with tempfile.TemporaryDirectory() as tmp:
        schema, out = Path(tmp) / "schema.json", Path(tmp) / "out.json"
        schema.write_text(json.dumps(SCHEMA))
        cmd = [
            "codex", "exec", "-m", CODEX_MODEL, "-c", 'model_reasoning_effort="high"',
            "-s", "read-only", "-C", tmp, "--skip-git-repo-check", "--ephemeral",
            "--output-schema", str(schema), "-o", str(out), "-",
        ]
        done = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=1800)
        if done.returncode != 0 or not out.exists():
            return {"error": f"codex exit {done.returncode}: {done.stderr.strip()[-300:]}"}
        try:
            return json.loads(out.read_text())
        except json.JSONDecodeError as e:
            return {"error": f"codex returned invalid JSON: {e}"}


def assess_claude(client: anthropic.Anthropic, objectives_md: str, room: str, objective: Objective) -> dict:
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=64000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        thinking={"type": "adaptive"},
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=[
            {"type": "text", "text": INSTRUCTIONS},
            {"type": "text", "text": room, "cache_control": {"type": "ephemeral"}},
        ],
        messages=[
            {"role": "user", "content": _question(objectives_md, objective)}
        ],
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason != "end_turn":
        return {"error": f"stop_reason {msg.stop_reason}"}
    return json.loads("".join(b.text for b in msg.content if b.type == "text"))


def to_rows(objective_no: int, answer: dict, texts: dict[str, str]) -> list[Row]:
    by_year = {r["year"]: r for r in answer.get("rows", [])}
    return [_row(objective_no, year, by_year.get(year), answer.get("error"), texts) for year in YEARS]


def _row(no: int, year: int, r: dict | None, error: str | None, texts: dict[str, str]) -> Row:
    if r is None:
        return Row(no, year, "needs review", "", "", 0.0, f"No assessment returned ({error or 'year missing'}).")
    conf = round(min(max(r["confidence"], 0.0), 1.0), 2)
    row = Row(no, year, r["status"], r["value"], r["proving_document"], conf, r["reason"])
    if row.status == "needs review":
        return row
    if not any(d in row.proving_document for d in texts):
        return demote(row, "the cited proving document is not in the dataroom")
    doc = r.get("quote_document", "")
    if doc not in texts or not quote_found(r.get("quote", ""), texts[doc]):
        return demote(row, f"its quote was not found in {doc or 'the named document'}")
    if row.status == "met" and r.get("evidence_kind") == "self_declared":
        return demote(row, "its only proof is the company's own statement")
    if row.confidence < REVIEW_BELOW:
        return demote(row, f"confidence below {REVIEW_BELOW}")
    return row


def quote_found(quote: str, text: str) -> bool:
    q = _norm(quote)
    return len(q) >= 3 and q in _norm(text)


def _norm(text: str) -> str:
    return " ".join(text.split()).casefold()


def demote(row: Row, why: str) -> Row:
    row.reason = f"Model said {row.status!r} but {why}. {row.reason}"
    row.status = "needs review"
    return row
