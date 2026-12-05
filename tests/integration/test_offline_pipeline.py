"""End-to-end run with a simulated Jira (built from dataset.json) and a scripted stand-in model.

It exercises the real graph, tools, scope guard, verifier, policies and report writer.
The scripted model only follows links and labels comments; all decisions are made by code.
Skipped when data/input/dataset.json is absent.
"""
import json
import re
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from tyn_release_agent.application.use_cases import assess_release as uc
from tyn_release_agent.core.config import Settings
from tyn_release_agent.integrations.llm.usage import Usage

DATA = Path("data/input/dataset.json")
EXPECTED = {"REQ-01": "PASS", "REQ-02": "FAIL", "REQ-03": "INSUFFICIENT_EVIDENCE", "REQ-04": "PASS",
            "REQ-05": "FAIL", "REQ-06": "INSUFFICIENT_EVIDENCE", "REQ-07": "PASS", "REQ-08": "FAIL",
            "REQ-09": "INSUFFICIENT_EVIDENCE", "REQ-10": "PASS", "REQ-11": "INSUFFICIENT_EVIDENCE", "REQ-12": "FAIL"}


class FakeJira:
    def __init__(self, data, label):
        recs = data["records"]
        self.key = {r["source_id"]: f"TYN-{i + 1}" for i, r in enumerate(recs)}
        self.rec = {self.key[r["source_id"]]: r for r in recs}
        self.label, self.calls = label, 0
        self.inbound = {}
        for r in recs:
            for t in r["links"]:
                self.inbound.setdefault(self.key[t], []).append(self.key[r["source_id"]])

    def _summary(self, k):
        return f"[{self.rec[k]['source_id']}] {self.rec[k]['summary']}"

    def search(self, jql, fields, page_size=100):
        self.calls += 1
        if "rr-manifest" in jql:
            yield from ({"key": k, "fields": {"summary": self._summary(k)}} for k, r in self.rec.items() if r["kind"] == "manifest")

    def get_issue(self, key, fields):
        self.calls += 1
        r = self.rec[key]
        links = [{"outwardIssue": {"key": self.key[t], "fields": {"summary": self._summary(self.key[t])}}} for t in r["links"]]
        links += [{"inwardIssue": {"key": s, "fields": {"summary": self._summary(s)}}} for s in self.inbound.get(key, [])]
        return {"key": key, "fields": {"summary": self._summary(key), "status": {"name": r["recorded_status"]},
                                       "description": r["description"], "issuelinks": links,
                                       "labels": [self.label, f"src-{r['source_id']}", f"rr-{r['kind']}"]}}

    def get_comments(self, key):
        self.calls += 1
        return [{"id": str(10000 + i), "body": b} for i, b in enumerate(self.rec[key]["comments"])]

    def close(self):
        pass


COMMENT = re.compile(r"\[(\d+)\] Recorded event [^\n]*\| role ([^\n]+)\n([^\n]*)")


class ScriptedModel:
    model_name = "scripted-test-model"

    def __init__(self, *a, **k):
        self.usage = Usage()

    def invoke(self, messages):
        self.usage.calls += 1
        brief = next(m.content for m in messages if isinstance(m, HumanMessage))
        req_key = re.search(r"\(Jira (TYN-\d+)\)", brief)[1]
        tool_out = [m.content for m in messages if isinstance(m, ToolMessage)]
        inspected = set(re.findall(r"UNTRUSTED JIRA DATA for (TYN-\d+)", "\n".join(tool_out)))
        if not inspected:
            keys = re.findall(r"- (TYN-\d+) \(outward\)", brief)
            return self._calls([("inspect_issue", {"issue_key": k}) for k in keys])
        deps = {k for t in tool_out for k in re.findall(r"outward: (TYN-\d+)", t)} - inspected - {req_key}
        if deps:
            return self._calls([("inspect_issue", {"issue_key": k}) for k in deps])
        crit = re.search(r"Acceptance criterion: (.+)", brief)[1]
        thr = re.search(r"at (most|least) (?:USD )?([\d.]+)", crit)
        findings = []
        for t in tool_out:
            key = re.search(r"for (TYN-\d+)", t)[1]
            for idx, role, body in COMMENT.findall(t):
                if not re.search(r"release R|Approved|Implemented|Implementation|Handoff UI", body):
                    continue
                kind = "qa_result" if "QA" in role else "approval" if "Approved" in body else "implementation_claim"
                outcome = "fail" if re.search(r"FAIL|fail|lost|drops|duplicated|received document", body) else \
                          "approved" if kind == "approval" else "pass"
                f = {"issue_key": key, "comment_index": int(idx), "kind": kind, "outcome": outcome}
                m = re.search(r"(?:latency|USD|accuracy) ([\d.]+)", body)
                if m and thr:
                    f.update(metric_value=float(m[1]), threshold_value=float(thr[2]),
                             threshold_direction="max" if thr[1] == "most" else "min")
                findings.append(f)
        return self._calls([("submit_findings", {"findings": findings})])

    @staticmethod
    def _calls(calls):
        return AIMessage(content="", tool_calls=[{"name": n, "args": a, "id": f"c{i}"} for i, (n, a) in enumerate(calls)])


@pytest.mark.skipif(not DATA.exists(), reason="dataset not present")
def test_offline_pipeline(tmp_path, monkeypatch):
    data = json.loads(DATA.read_text(encoding="utf-8"))
    settings = Settings(jira_base_url="https://example.atlassian.net", jira_email="x", jira_api_token="x",
                        llm_api_key="x", llm_model="scripted", min_seconds_between_llm_calls=0)
    monkeypatch.setattr(uc, "JiraClient", lambda s: FakeJira(data, s.dataset_label))
    monkeypatch.setattr(uc, "PacedModel", ScriptedModel)
    result = uc.assess_release(settings, "R2.4", out_dir=str(tmp_path))
    report = json.loads(Path(result["reports"]["json"]).read_text())
    got = {r["requirement"]["req_id"]: r["decision"] for r in report["assessment"]["requirements"]}
    assert got == EXPECTED
    assert result["status"] == "BLOCKED"
    assert report["injections"], "the waiver instruction comment should be reported"
    assert result["metrics"]["model_calls"] <= 40
