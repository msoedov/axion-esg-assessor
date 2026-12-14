import json
import os
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from axion.judge import Row, demote
from axion.objectives import Objective

URL = "https://openrouter.ai/api/alpha/decisions"
MODEL = "typesafe/jev-1.14"
MET_BELOW = 0.2  # a "met" row whose cited documents all score below this goes to review
NOT_MET_FROM = 0.9  # a "not met" row with any document at or above this goes to review


def second_opinion(objective: Objective, texts: dict[str, str], rows: list[Row]) -> list[Row]:
    """Jev reads each document alone and can only move a row to "needs review"."""
    checked = [r for r in rows if r.status in ("met", "not met")]
    if not checked or not os.environ.get("OPENROUTER_API_KEY"):
        return rows
    questions = {
        f"y{r.year}": {
            "type": "noul",
            "instructions": f"This document shows that the objective below was met on {r.year} data "
            f"(calendar year {r.year}) for the company the dataroom is about.\n\n{objective.text}",
        }
        for r in checked
    }
    with ThreadPoolExecutor(max_workers=8) as pool:
        scores = dict(zip(texts, pool.map(lambda name: _ask(name, texts[name], questions), texts)))
    for r in checked:
        by_doc = {name: s[f"y{r.year}"] for name, s in scores.items() if f"y{r.year}" in s}
        _apply(r, by_doc)
    return rows


def _apply(row: Row, by_doc: dict[str, float]) -> None:
    if not by_doc:
        return
    if row.status == "met":
        cited = {n: p for n, p in by_doc.items() if n in row.proving_document}
        if cited and max(cited.values()) < MET_BELOW:
            demote(row, f"Jev reads the cited documents as not showing it met (best P={max(cited.values()):.2f})")
        return
    name, p = max(by_doc.items(), key=lambda kv: kv[1])
    if p >= NOT_MET_FROM:
        demote(row, f"Jev reads {name} as showing it met (P={p:.2f})")


def _ask(name: str, text: str, questions: dict) -> dict[str, float]:
    body = {"model": MODEL, "state": {"document": name, "text": text}, "questions": questions}
    req = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            answers = json.loads(resp.read())["answers"]
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError):
        return {}
    return {q: a["noul"] for q, a in answers.items() if a.get("type") == "noul"}
