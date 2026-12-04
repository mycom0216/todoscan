"""디렉터리 순회와 제외 패턴."""
from __future__ import annotations
import os
import stat
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path

from .parser import LANGS, TodoItem, parse_file

DEFAULT_EXCLUDES = [".git/", "node_modules/", "__pycache__/"]


@dataclass
class ScanResult:
    items: list[TodoItem] = field(default_factory=list)
    files_scanned: int = 0
    files_skipped: int = 0  # 지원하지 않는 확장자, 바이너리, 비정규 파일


def is_excluded(rel_posix: str, is_dir: bool, patterns: list[str]) -> bool:
    """.gitignore 스타일의 단순 매칭. 'x/'는 디렉터리 이름, 그 외는 경로 또는 이름."""
    parts = rel_posix.split("/")
    for pattern in patterns:
        if pattern.endswith("/"):
            pat = pattern.rstrip("/")
            comps = parts if is_dir else parts[:-1]
            if any(fnmatch(c, pat) for c in comps):
                return True
        elif fnmatch(rel_posix, pattern) or any(fnmatch(c, pattern) for c in parts):
            return True
    return False


def scan_dir(root: str | Path, exclude: list[str] | None = None) -> ScanResult:
    root = Path(root)
    patterns = DEFAULT_EXCLUDES + list(exclude or [])
    result = ScanResult()
    def raise_scan_error(error: OSError) -> None:
        raise error

    for dirpath, dirnames, filenames in os.walk(root, onerror=raise_scan_error, followlinks=False):
        rel_dir = Path(dirpath).relative_to(root).as_posix()
        rel_dir = "" if rel_dir == "." else rel_dir
        dirnames[:] = sorted(
            d for d in dirnames
            if not is_excluded(f"{rel_dir}/{d}".lstrip("/"), True, patterns)
        )
        for name in sorted(filenames):
            rel = f"{rel_dir}/{name}".lstrip("/")
            if is_excluded(rel, False, patterns):
                continue
            ext = Path(name).suffix.lower()
            source = root / rel
            if ext not in LANGS or not stat.S_ISREG(source.lstat().st_mode):
                result.files_skipped += 1
                continue
            data = source.read_bytes()
            if b"\0" in data[:4096]:
                result.files_skipped += 1
                continue
            result.files_scanned += 1
            content = data.decode("utf-8", errors="replace")
            result.items.extend(parse_file(rel, content, ext))
    return result
