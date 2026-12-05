"""Writes report.md and report.json."""
import json
from pathlib import Path

from .report_builder import build_markdown


def write_reports(ra, metrics, injections, manifest_key, settings, out: Path, stamp: str) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    md = out / f"release-readiness-{stamp}.md"
    js = out / f"release-readiness-{stamp}.json"
    md.write_text(build_markdown(ra, metrics, injections, manifest_key, settings), encoding="utf-8")
    js.write_text(json.dumps({"assessment": ra.model_dump(mode="json"), "metrics": metrics,
                              "injections": injections}, indent=2), encoding="utf-8")
    return {"markdown": str(md), "json": str(js)}
