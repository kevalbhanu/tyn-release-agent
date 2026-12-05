# TYN Release Evidence Agent

A tool-using AI agent that decides whether release **R2.4** of `atlas-assistant` is ready, using only evidence recorded in Jira.
It imports the supplied dataset into a Jira Cloud project, lets an LLM investigate each requirement through scoped Jira tools,
verifies every cited comment in code, applies the manifest's rules deterministically, and writes an evidence-backed report,
an investigation trace and run metrics.

## Result of the submitted run
**BLOCKED.** PASS: REQ-01, 04, 07, 10. FAIL: REQ-02, 05, 08, 12. INSUFFICIENT_EVIDENCE: REQ-03, 06, 09, 11.
Model `nvidia/nemotron-3-ultra-550b-a55b:free` via OpenRouter: 25 model calls, 74,824 tokens, 52 tool calls,
69 Jira HTTP calls, 318 s. All 12 investigations completed; no cited finding was rejected by verification.

## Outputs of the submitted run
- Report: `outputs/reports/release-readiness-*.md` (and `.json`)
- Investigation trace (every model and tool call): `outputs/traces/trace-*.jsonl`
- Metrics (elapsed time, model calls, tokens, tool and Jira calls): `outputs/metrics/metrics-*.json`
- Import summary and source-ID → Jira-key map: `outputs/import/`

## Setup (Windows PowerShell)
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pip install -e .
Copy-Item .env.example .env   # then fill in the values
```
Requires Python 3.10+. `.env` holds the Jira email + API token and the model key; it is git-ignored.

| Variable | Meaning |
|---|---|
| `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN` | Jira Cloud site and Basic-auth credentials |
| `JIRA_PROJECT_KEY`, `DATASET_LABEL` | Project (`TYN`) and dataset scope label (`tyn-release-assessment-v2`) |
| `JIRA_ISSUE_TYPE`, `JIRA_LINK_TYPE` | Issue type and link type used by the importer (`Task`, `Relates`) |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | OpenAI-compatible endpoint (OpenRouter) and a tool-calling model |
| `MAX_TURNS_PER_REQUIREMENT`, `MIN_SECONDS_BETWEEN_LLM_CALLS` | Execution bounds and pacing |

## Run
```powershell
# 1. Import (repeatable: existing issues are found by their src-<ID> label, only missing parts are added)
python scripts/import_dataset.py data/input/dataset.json

# Optional: check that a model returns tool calls (1 model request)
python scripts/check_model.py <model-id>

# 2. Assess
python scripts/run_assessment.py --project TYN --label tyn-release-assessment-v2 --release R2.4

# Tests (unit tests per trap + offline end-to-end run with simulated Jira and a scripted model)
pytest -q
```
Place the supplied `dataset.json` in `data/input/` (it is not committed).

## How it works
```
scripts/run_assessment.py
  └─ application/use_cases/assess_release.py
       1. tools/jira/get_manifest.py   find the manifest (label rr-manifest), target, 12 linked requirements
       2. agents/graph (LangGraph)     per requirement: agent <-> tools until submit_findings or budget
            tools/jira/inspect_issue   issue + directed links + ALL comments (paginated), marked untrusted
            tools/jira/search_issues   fallback text search, JQL built in code
            tools/jira/scope.py        refuses anything outside project + dataset label
       3. application/services/evidence_verifier.py  cited comment must exist; scope/actor/role re-read from text
       4. domain/policies/             applicability -> authority -> supersession -> defects -> outcomes/thresholds -> conflicts
       5. reporting/ + observability/  report, trace, metrics
```
More detail: [docs/design.md](docs/design.md).
