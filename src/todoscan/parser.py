"""주석 추출과 TODO 태그 파싱. 정규식 기반이며 언어 파서가 아니다(한계는 README 참고)."""
from __future__ import annotations
import re
from dataclasses import dataclass
from datetime import date

KINDS = ("TODO", "FIXME", "HACK", "XXX")

# 확장자 -> (한 줄 주석 기호, 블록 주석 /* */ 지원 여부)
LANGS: dict[str, tuple[tuple[str, ...], bool]] = {
    ".py": (("#",), False),
    ".sh": (("#",), False),
    ".rb": (("#",), False),
    ".js": (("//",), True),
    ".jsx": (("//",), True),
    ".ts": (("//",), True),
    ".tsx": (("//",), True),
    ".java": (("//",), True),
    ".kt": (("//",), True),
    ".go": (("//",), True),
    ".c": (("//",), True),
    ".cpp": (("//",), True),
    ".cs": (("//",), True),
    ".sql": (("--",), True),
}

_TAG = re.compile(
    r"^[\s*]*(TODO|FIXME|HACK|XXX)(?![A-Za-z0-9_])\s*(?:\(([^)]*)\))?\s*:?\s*(.*)$"
)
_DATE_LOOSE = re.compile(r"^\d{4}-\d{1,2}-\d{1,2}$")
_ISSUE = re.compile(r"(?<![\w&])#(\d+)\b|\b([A-Z]{2,}-\d+)\b")


@dataclass(frozen=True)
class TodoItem:
    file: str
    line: int
    kind: str
    author: str | None
    date: str | None  # 입력 문자열 그대로
    date_invalid: bool
    issue: str | None
    text: str


def _find_start(line: str, markers: tuple[str, ...], block: bool):
    """문자열 리터럴 밖에서 처음 나오는 주석 시작 위치와 기호를 찾는다."""
    quote = None
    i, n = 0, len(line)
    while i < n:
        ch = line[i]
        if quote:
            # 문자열에서 이스케이프 문자 다음 한 글자를 건너뛴다. 그 글자가 따옴표여도 문자열이 끝났다고 처리하지 않기 위해서다.
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in "\"'":
            quote = ch
            i += 1
            continue
        if block and line.startswith("/*", i):
            return i, "/*"
        for m in markers:
            if line.startswith(m, i):
                return i, m
        i += 1
    return None


def extract_comments(lines: list[str], ext: str) -> list[tuple[int, str]]:
    """(줄 번호, 주석 본문) 목록. 줄 번호는 1부터."""
    if ext not in LANGS:
        return []
    markers, block = LANGS[ext]
    out: list[tuple[int, str]] = []
    # 블록 주석 안인지 여부는 줄 사이에 이어진다. 반면 일반 문자열 시작 위치를 찾는 도우미는 매 줄 새로 시작하므로 여러 줄 문자열까지 이해하는 언어 파서는 아니다.
    in_block = False
    for no, line in enumerate(lines, 1):
        if in_block:
            end = line.find("*/")
            if end >= 0:
                out.append((no, line[:end]))
                in_block = False
            else:
                out.append((no, line))
            continue
        # 빠른 경로: 주석 기호가 아예 없는 줄은 문자 단위 스캔을 건너뛴다
        if not (any(m in line for m in markers) or (block and "/*" in line)):
            continue
        found = _find_start(line, markers, block)
        if not found:
            continue
        idx, marker = found
        if marker == "/*":
            rest = line[idx + 2:]
            end = rest.find("*/")
            if end >= 0:
                out.append((no, rest[:end]))
            else:
                out.append((no, rest))
                in_block = True
        else:
            out.append((no, line[idx + len(marker):]))
    return out


def parse_tag(text: str) -> dict | None:
    """주석 본문이 TODO 태그로 시작하면 필드를 돌려준다."""
    m = _TAG.match(text)
    if not m:
        return None
    kind, inner, rest = m.group(1), m.group(2), m.group(3).strip()
    author = None
    date_str = None
    invalid = False
    if inner is not None:
        for part in (p.strip() for p in inner.split(",")):
            if not part:
                continue
            if _DATE_LOOSE.match(part):
                if date_str is None:
                    date_str = part
                    try:
                        # 날짜처럼 보이는 입력을 먼저 보존하고 실제 달력 날짜는 별도로 검사한다. 형식 오류면 항목을 버리지 않고 후속 규칙에서 지적할 수 있도록 표시한다.
                        date.fromisoformat(part)
                    except ValueError:
                        invalid = True
            elif author is None:
                author = part
    im = _ISSUE.search(rest)
    issue = None
    if im:
        issue = im.group(1) and "#" + im.group(1) or im.group(2)
    return {
        "kind": kind,
        "author": author,
        "date": date_str,
        "date_invalid": invalid,
        "issue": issue,
        "text": rest,
    }


def parse_file(rel_path: str, content: str, ext: str) -> list[TodoItem]:
    items: list[TodoItem] = []
    for no, text in extract_comments(content.splitlines(), ext):
        tag = parse_tag(text)
        if tag:
            items.append(TodoItem(file=rel_path, line=no, **tag))
    return items
