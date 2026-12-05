"""Import dataset.json into Jira. Safe to rerun.

Usage: python scripts/import_dataset.py data/input/dataset.json
"""
import json
import sys

from tyn_release_agent.application.use_cases.import_dataset import import_dataset
from tyn_release_agent.core.config import get_settings
from tyn_release_agent.core.logging import setup_logging

if __name__ == "__main__":
    setup_logging()
    path = sys.argv[1] if len(sys.argv) > 1 else "data/input/dataset.json"
    print(json.dumps(import_dataset(path, get_settings()), indent=2))
