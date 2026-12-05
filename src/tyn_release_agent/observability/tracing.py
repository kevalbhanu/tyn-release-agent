"""Investigation trace: one JSON line per event (model call, tool call, verification, decision)."""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path


class Trace:
    def __init__(self):
        self.events: list[dict] = []
        self._t0 = time.perf_counter()
        self._lock = threading.Lock()

    def event(self, scope: str, kind: str, data: dict) -> None:
        with self._lock:
            self.events.append({"t": round(time.perf_counter() - self._t0, 2),
                                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                "scope": scope, "event": kind, **data})

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as fh:
            for e in self.events:
                fh.write(json.dumps(e, default=str) + "\n")

    def count(self, kind: str) -> int:
        return sum(1 for e in self.events if e["event"] == kind)
