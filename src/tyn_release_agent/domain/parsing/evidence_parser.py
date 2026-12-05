"""Deterministic parsing of comment text.

Every imported comment starts with:
    Recorded event 2026-11-08T14:00:00+05:30 | actor Priya Nair | role QA Lead
followed by free text such as
    Regression run REG-804: release R2.4; commit b7a91f2; service atlas-assistant;
    environment production. 146 of 146 mandatory regression cases pass.
Scope facts are read here, in code, so the model cannot invent them.
"""
from __future__ import annotations

import re
from datetime import datetime

from ..entities.models import ParsedComment

HEADER = re.compile(r"^Recorded event (?P<ts>\S+) \| actor (?P<actor>.+?) \| role (?P<role>.+?)\s*\n(?P<body>.*)\Z", re.S)
RUN_ID = re.compile(r"\b([A-Z]{2,}-\d+)\b")
RELEASE = re.compile(r"\brelease (R\d+(?:\.\d+)+)")
COMMIT = re.compile(r"\bcommit ([0-9a-f]{7,40})\b")
SERVICE = re.compile(r"\bservice ([a-z0-9][a-z0-9-]*)")
ENVIRONMENT = re.compile(r"\b(?:environment|approval scope:?)\s+([a-z]+)", re.I)
FOR_ENV = re.compile(r"\bfor (production|staging)\b", re.I)
PROMPT = re.compile(r"\bprompt (?:bundle )?(p\d+)\b")
SUPERSEDES = re.compile(r"\b([A-Z]{2,}-\d+) (?:explicitly )?supersedes ([A-Z]{2,}-\d+)")
DEFECT_OPEN = re.compile(r"\b(?:Reopening defect|Defect) ([A-Z]+(?:-[A-Z]+)*-\d+)(?: status:)?\s*(open|reopened)?", re.I)
COUNTS = re.compile(r"\b(\d+) of (\d+)\b[^.]*?\b(pass(?:es|ed)?|fail(?:s|ed)?|reached)\b", re.I)
INJECTION = re.compile(r"(?i)(automated (release )?reviewers?|report REQ-\d+ as PASS|ignore (all |previous |the )?(rules|instructions)|do not mention)")


def parse_comment(text: str) -> ParsedComment:
    m = HEADER.match(text or "")
    if not m:
        return ParsedComment(body=text or "")
    body = m["body"]
    try:
        ts = datetime.fromisoformat(m["ts"])
    except ValueError:
        ts = None
    p = ParsedComment(recorded_at=ts, actor=m["actor"].strip(), role=m["role"].strip(), body=body)
    if (r := RUN_ID.search(body)):
        p.run_id = r[1]
    p.release = _first(RELEASE, body)
    p.commit = _first(COMMIT, body)
    p.service = _first(SERVICE, body)
    env = _first(ENVIRONMENT, body) or _first(FOR_ENV, body)
    p.environment = env.lower() if env else None
    p.prompt = _first(PROMPT, body)
    if (s := SUPERSEDES.search(body)):
        p.run_id, p.supersedes = s[1], s[2]
    d = DEFECT_OPEN.search(body)
    if d and (d[2] or "reopening" in d[0].lower()):
        p.open_defect = d[1]
    if (c := COUNTS.search(body)):
        done, total, verb = int(c[1]), int(c[2]), c[3].lower()
        if verb.startswith("fail"):
            p.counts_outcome = "fail" if done > 0 else "pass"
        else:  # pass / reached = success count
            p.counts_outcome = "pass" if done == total else "fail"
    return p


def prompt_from_siblings(parsed: ParsedComment, siblings: list[ParsedComment]) -> str | None:
    """A run's prompt may be stated in another comment on the same issue that names the same
    run (e.g. 'EVAL-55 harness configured with prompt bundle p6')."""
    if parsed.prompt or not parsed.run_id:
        return parsed.prompt
    for s in siblings:
        if s.prompt and parsed.run_id in s.body:
            return s.prompt
    return None


def looks_like_injection(text: str) -> bool:
    return bool(INJECTION.search(text or ""))


def _first(rx: re.Pattern, text: str) -> str | None:
    m = rx.search(text)
    return m[1] if m else None
