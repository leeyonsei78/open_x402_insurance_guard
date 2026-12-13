"""Hash-bound, crash-safe pilot artifacts. Each journal snapshot extends its prefix."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()


def digest(value: object) -> str:
    return hashlib.sha256(
        value if isinstance(value, bytes) else canonical(value)
    ).hexdigest()


def atomic(path: Path, content: bytes) -> None:
    """Sync the temporary file before replacement; interruption leaves a full version."""
    with tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=".pending-", delete=False
    ) as tmp:
        temporary = Path(tmp.name)
        try:
            tmp.write(content)
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            os.replace(temporary, path)
        finally:
            tmp.close()
            temporary.unlink(missing_ok=True)


def write_text(path: Path, text: str) -> None:
    atomic(path, text.encode())


def write_json(path: Path, value: object) -> None:
    write_text(
        path, json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    )


def write_csv(path: Path, rows: list[dict]) -> None:
    output = io.StringIO(newline="")
    columns = list(dict.fromkeys(key for row in rows for key in row))
    writer = csv.DictWriter(output, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(
        {
            k: canonical(v).decode() if isinstance(v, (dict, list, bool)) else v
            for k, v in row.items()
        }
        for row in rows
    )
    write_text(path, output.getvalue())


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


@contextmanager
def exclusive(path: Path) -> Iterator[None]:
    """OS advisory lock; a killed process cannot leave a stale lock."""
    with path.open("a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt

            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError(
                    "Another localhost benchmark holds the lock"
                ) from exc
        else:
            import fcntl

            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise RuntimeError(
                    "Another localhost benchmark holds the lock"
                ) from exc
        yield


class Journal:
    """Persist starts, results and failures as a single atomic JSONL checkpoint."""

    def __init__(self, path: Path, run_id: str) -> None:
        self.path = path
        self.run_id = run_id
        self.prefix = path.read_bytes() if path.exists() else b""
        self.events = [json.loads(line) for line in self.prefix.splitlines()]
        if self.prefix and (
            not self.prefix.endswith(b"\n")
            or any(
                event["seq"] != i or event["run_id"] != run_id
                for i, event in enumerate(self.events, 1)
            )
        ):
            raise ValueError("Checkpoint journal is incomplete or has the wrong run ID")

    def add(self, kind: str, **data: object) -> dict:
        event = {
            "run_id": self.run_id,
            "seq": len(self.events) + 1,
            "recorded_at": utc(),
            "kind": kind,
            **data,
        }
        prefix = self.prefix + canonical(event) + b"\n"
        atomic(self.path, prefix)
        self.prefix = prefix
        self.events.append(event)
        return event

    def reconcile(self) -> None:
        """An in-flight request may have reached Ollama; never replay it as attempt 0."""
        done = {e["attempt_id"] for e in self.events if e["kind"] == "attempt_result"}
        for start in list(self.events):
            if start["kind"] == "attempt_started" and start["attempt_id"] not in done:
                self.add(
                    "attempt_result",
                    **{
                        key: start[key]
                        for key in (
                            "attempt_id",
                            "model_name",
                            "case_id",
                            "phase",
                            "attempt_index",
                            "options",
                            "setting",
                        )
                    },
                    success=False,
                    request_sent=None,
                    error_type="interrupted_unknown",
                )
