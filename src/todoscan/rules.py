"""부채 판정 규칙 TS001~TS005."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date

from .parser import TodoItem

SEVERITY_ORDER = {"LOW": 1, "MEDIUM": 2, "HIGH": 3}

RULES = {
    "TS001": "오래된 항목",
    "TS002": "이슈 번호 없음",
    "TS003": "작성자 없음",
    "TS004": "날짜 없음",
    "TS005": "날짜 형식 오류",
}


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: str
    file: str
    line: int
    kind: str
    message: str


def evaluate(item: TodoItem, today: date, stale_days: int) -> list[Finding]:
    out: list[Finding] = []

    def add(rule: str, severity: str, msg: str) -> None:
        out.append(Finding(rule, severity, item.file, item.line, item.kind, msg))

    if item.date is None:
        add("TS004", "LOW", "날짜가 없어 경과 기간을 알 수 없습니다")
    elif item.date_invalid:
        add("TS005", "LOW", f"날짜 '{item.date}'를 해석할 수 없습니다")
    else:
        age = (today - date.fromisoformat(item.date)).days
        if age > stale_days:
            sev = "HIGH" if item.kind in ("FIXME", "HACK") else "MEDIUM"
            add("TS001", sev, f"{age}일 경과 (기준 {stale_days}일)")
    if item.issue is None:
        add("TS002", "LOW", "이슈 번호가 없습니다")
    if item.author is None:
        add("TS003", "LOW", "작성자가 없습니다")
    return out
