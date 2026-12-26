"""Crash-safe file writes: temp file in the same directory, then ``os.replace``.

Standard library only: the simulation scripts load this file by path.
"""

import io
import json
import os
import tempfile


def write_text_atomic(path: str, text: str, newline: str | None = None) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".", suffix=".tmp")
    try:
        with io.open(fd, "w", encoding="utf-8", newline=newline) as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise


def write_json_atomic(path: str, data) -> None:
    write_text_atomic(path, json.dumps(data, ensure_ascii=False, indent=2))
