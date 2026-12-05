"""Run metrics: elapsed time, model calls and tokens, tool and Jira call counts."""
import json
from pathlib import Path


def build_metrics(elapsed: float, model_name: str, usage, trace, jira_calls: int) -> dict:
    return {
        "elapsed_seconds": round(elapsed, 1),
        "model": model_name,
        "model_calls": usage.calls,
        "model_call_failures": usage.failures,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "total_tokens": usage.input_tokens + usage.output_tokens,
        "tool_calls": trace.count("tool_call"),
        "jira_http_calls": jira_calls,
    }


def write_metrics(metrics: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
