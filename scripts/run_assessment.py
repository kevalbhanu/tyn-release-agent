"""Run the release assessment against Jira.

Usage: python scripts/run_assessment.py --project TYN --label tyn-release-assessment-v2 --release R2.4
"""
import argparse
import json

from tyn_release_agent.application.use_cases.assess_release import assess_release
from tyn_release_agent.core.config import get_settings
from tyn_release_agent.core.logging import setup_logging

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", help="Jira project key (default from .env)")
    ap.add_argument("--label", help="dataset scope label (default from .env)")
    ap.add_argument("--release", required=True, help="target release, e.g. R2.4")
    args = ap.parse_args()
    setup_logging()
    settings = get_settings()
    overrides = {k: v for k, v in {"jira_project_key": args.project, "dataset_label": args.label}.items() if v}
    if overrides:
        settings = settings.model_copy(update=overrides)
    print(json.dumps(assess_release(settings, args.release), indent=2))
