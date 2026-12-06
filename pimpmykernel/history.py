"""Lokaler Build-Verlauf und Erkennung vorhandener Paketexporte."""

from __future__ import annotations

import json
import os
import stat
import tempfile
from dataclasses import dataclass
from datetime import datetime
from itertools import chain
from pathlib import Path
from typing import BinaryIO

from .models import VERSION_RE


OUTCOMES = frozenset({"pending", "exported", "failed", "cancelled"})
METADATA_LIMIT = 256 * 1024
PREVIEW_LIMIT = 512 * 1024


@dataclass(frozen=True)
class HistoryEntry:
    version: str
    created: datetime
    outcome: str
    log_path: Path
    directory: Path | None = None


def save_entry(state: Path, entry: HistoryEntry) -> None:
    folder = state / "history"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = folder / (entry.log_path.stem + ".json")
    data = {"schema": 1, "version": entry.version, "created": entry.created.isoformat(),
            "outcome": entry.outcome, "directory": str(entry.directory) if entry.directory else None}
    fd, name = tempfile.mkstemp(prefix=".build-", dir=folder)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def _open_regular(path: Path) -> BinaryIO:
    stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb")
    if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
        stream.close()
        raise OSError(str(path))
    return stream


def read_preview(path: Path, *, tail: bool) -> tuple[str, bool]:
    with _open_regular(path) as stream:
        truncated = os.fstat(stream.fileno()).st_size > PREVIEW_LIMIT
        if truncated and tail:
            stream.seek(-PREVIEW_LIMIT, os.SEEK_END)
        data = stream.read(PREVIEW_LIMIT + 1)
    return data[:PREVIEW_LIMIT].decode("utf-8", errors="replace"), truncated or len(data) > PREVIEW_LIMIT


def _read_metadata(path: Path, log_path: Path, directory: Path | None = None) -> HistoryEntry | None:
    try:
        with _open_regular(path) as stream:
            raw = stream.read(METADATA_LIMIT + 1)
        if len(raw) > METADATA_LIMIT:
            return None
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get("schema") != 1:
            return None
        version = data["version"]
        if (not isinstance(version, str) or not version.endswith("-pmk")
                or not VERSION_RE.fullmatch(version.removesuffix("-pmk"))):
            return None
        created = datetime.fromisoformat(data["created"])
        if created.utcoffset() is None:
            return None
        if directory is not None:
            return HistoryEntry(version, created, "exported", log_path, directory)
        outcome = data["outcome"]
        directory = Path(data["directory"]) if data.get("directory") is not None else None
        if (outcome not in OUTCOMES or (directory is not None and
                                     (not directory.is_absolute() or "\0" in str(directory)))):
            return None
        return HistoryEntry(version, created, outcome, log_path, directory)
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return None


def _resolved(path: Path) -> Path | None:
    try:
        return path.resolve()
    except (OSError, RuntimeError, ValueError):
        return None


def load_history(state: Path, export_folders: list[Path]) -> list[HistoryEntry]:
    entries = []
    for path in (state / "history").glob("build-*.json"):
        entry = _read_metadata(path, state / "logs" / (path.stem + ".log"))
        if entry is not None:
            entries.append(entry)
    exported = {_resolved(entry.directory) for entry in entries if entry.directory is not None}
    for folder in dict.fromkeys(export_folders):
        for path in chain((folder,), folder.glob("linux-*-pmk-*")):
            directory = _resolved(path)
            if directory is None or directory in exported:
                continue
            entry = _read_metadata(directory / "manifest.json", directory / "build.log", directory)
            if entry is not None:
                entries.append(entry)
                exported.add(directory)
    return sorted(entries, key=lambda entry: entry.created, reverse=True)
