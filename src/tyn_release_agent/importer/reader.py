"""Read dataset.json from disk."""
import json
from pathlib import Path

from ..core.exceptions import DatasetValidationError


def read_dataset(path: str | Path) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise DatasetValidationError(f"Dataset not found: {path}") from None
    except json.JSONDecodeError as exc:
        raise DatasetValidationError(f"Dataset is not valid JSON: {exc}") from None
