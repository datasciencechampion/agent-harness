"""One JSON line per run: how it ended, and what was running."""

import json
from datetime import datetime, timezone


def write_trace(path: str, result, **meta) -> dict:
    record = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **meta, **result.summary()}
    with open(path, "a") as f:
        f.write(json.dumps(record) + "\n")
    return record
