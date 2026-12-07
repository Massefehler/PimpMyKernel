"""Gemeinsame Speichergrenzen für Build und Platzanzeige."""

import shutil
import stat
from pathlib import Path


GIB = 1024**3
EXPORT_OVERHEAD = 16 * 1024**2


def workspace_minimum(skip_debug: bool) -> int:
    # Measured peak with a full Ubuntu configuration (Linux 7.3.8): 6.6 GiB without debug
    # symbols. With them, objects, modules, vmlinux and the -dbg package grow to an estimated
    # 25-30 GiB.
    return (10 if skip_debug else 30) * GIB


def available_space(path: Path) -> tuple[int, int]:
    """Freie Bytes und Geräte-ID, auch für einen erst anzulegenden Ordner."""
    directory = path.resolve()
    while True:
        try:
            info = directory.stat()
        except FileNotFoundError:
            if directory == directory.parent:
                raise
            directory = directory.parent
            continue
        if not stat.S_ISDIR(info.st_mode):
            raise NotADirectoryError(str(directory))
        return shutil.disk_usage(directory).free, info.st_dev


def read_space(path: Path | None) -> tuple[int, int] | None:
    if path is None:
        return None
    try:
        return available_space(path)
    except (OSError, RuntimeError, ValueError):
        return None
