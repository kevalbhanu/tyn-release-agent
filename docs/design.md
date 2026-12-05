# Design notes

## Key decisions
- **The model investigates; code decides.** The LLM chooses which Jira issues to inspect and which comments are evidence,
  and labels each (kind, outcome, metric and threshold). Code then re-reads each cited comment from Jira and derives
  release, commit, service, environment, prompt, actor, role, run ID, supersession and defect status from the text itself.
  Applicability, authority, explicit supersession, open defects, numeric thresholds, conflicts and the overall status are
  deterministic rules in `domain/policies/`, unit-tested per dataset trap. The model cannot invent scope or override the manifest.
- **One bounded investigation per requirement** (LangGraph: `agent <-> tools`). Each has a fresh context and a turn budget
  (default 4). This keeps context small and stops an instruction planted in one ticket from affecting other requirements.
- **Tool design for a constrained model budget.** OpenRouter free models allow about 20 requests/minute and 50/day. `inspect_issue`
  returns an issue with its directed links and all comments in one call, the model is asked to batch calls, and calls are paced.
  A full run uses about 25 model calls.
- **Scope is enforced in code.** Every JQL query is built from project + dataset label; any issue without the label is refused.
- **Jira text is untrusted.** Tool output is wrapped in UNTRUSTED markers; comments that try to instruct reviewers are
  detected and listed in the report. Decisions never depend on such text because numbers and roles are checked in code.
- **Requirement discovery is deterministic.** The manifest defines the requirements, so reading it does not need model judgement;
  model calls are spent on evidence investigation.
- **Import fidelity.** Summary prefix and `src-<ID>` label keep source IDs; description and comment text are copied unchanged,
  so the recorded actor/role/time survive; statuses are set via transitions; links are created after all issues exist with
  direction preserved (the importer reads back the first link to calibrate Jira's inward/outward argument order).
- **Layered modular monolith** (core, domain, application, agents, tools, integrations, importer, reporting, observability),
  with folders created only when they hold real code. An HTTP API, Docker and CI were left out to spend the time on correctness.

## Failure handling
- Jira: timeouts on every call, retry with backoff on 429/5xx (honours Retry-After), typed errors for auth/not-found.
- Model: if a call fails or the budget runs out before findings are submitted, the requirement is reported as
  INSUFFICIENT_EVIDENCE marked **INCOMPLETE**, with the error in the trace. Nothing is guessed.
- Findings that cite issues not inspected through the tools, or comments that do not exist, are rejected and logged.

## Known limits
- The comment parser relies on the dataset's consistent phrasing ("release R2.4; commit ...", "Recorded event | actor | role").
  Free-form evidence written differently would be read as "scope not stated" and so be rejected (safe, but may under-approve).
- Outcome labels come from the model except where counts or numeric thresholds in the text let code decide.
- Supersession is recognised only when stated explicitly ("X supersedes Y"), by design.
- Free-tier model quality and rate limits affect completeness; the trace shows exactly what was done.

## How AI assistance was used
Claude was used as a pair programmer to analyse the brief and dataset, design the architecture and write the modules.
I reviewed each module, ran the unit tests and the offline end-to-end test, ran the import and assessment against my
Jira site, and can explain each component and decision rule.
