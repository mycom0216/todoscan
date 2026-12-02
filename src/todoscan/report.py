"""집계와 리포트(마크다운/JSON)."""
from __future__ import annotations
import json
from collections import Counter
from datetime import date

from .rules import RULES, SEVERITY_ORDER, Finding, evaluate
from .scanner import ScanResult

NO_AUTHOR = "(작성자 없음)"


def build_summary(result: ScanResult, today: date, stale_days: int) -> dict:
    findings: list[Finding] = []
    for item in result.items:
        findings.extend(evaluate(item, today, stale_days))
    findings.sort(key=lambda f: (-SEVERITY_ORDER[f.severity], f.file, f.line, f.rule))

    by_file: dict[str, dict[str, int]] = {}
    for item in result.items:
        by_file.setdefault(item.file, {"items": 0, "findings": 0})["items"] += 1
    for f in findings:
        by_file.setdefault(f.file, {"items": 0, "findings": 0})["findings"] += 1

    return {
        "today": today.isoformat(),
        "stale_days": stale_days,
        "files_scanned": result.files_scanned,
        "files_skipped": result.files_skipped,
        "items_total": len(result.items),
        "findings_total": len(findings),
        "by_severity": dict(Counter(f.severity for f in findings)),
        "by_rule": dict(sorted(Counter(f.rule for f in findings).items())),
        "by_kind": dict(sorted(Counter(i.kind for i in result.items).items())),
        "by_author": dict(sorted(Counter(i.author or NO_AUTHOR for i in result.items).items())),
        "by_file": dict(sorted(by_file.items())),
        "findings": [
            {"rule": f.rule, "severity": f.severity, "file": f.file, "line": f.line,
             "kind": f.kind, "message": f.message}
            for f in findings
        ],
    }


def to_json(summary: dict) -> str:
    return json.dumps(summary, ensure_ascii=False, indent=2)


def to_markdown(summary: dict) -> str:
    s = summary
    sev = s["by_severity"]
    lines = [
        "# TodoScan 리포트",
        "",
        f"- 기준일: {s['today']} (오래됨 기준 {s['stale_days']}일)",
        f"- 검사한 파일: {s['files_scanned']}개 (건너뜀 {s['files_skipped']}개)",
        f"- TODO 항목: {s['items_total']}건 / 지적: {s['findings_total']}건 "
        f"(HIGH {sev.get('HIGH', 0)}, MEDIUM {sev.get('MEDIUM', 0)}, LOW {sev.get('LOW', 0)})",
        "",
        "## 종류별",
        "| 종류 | 건수 |",
        "|---|---|",
    ]
    lines += [f"| {k} | {v} |" for k, v in s["by_kind"].items()]
    lines += ["", "## 작성자별", "| 작성자 | 건수 |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in s["by_author"].items()]
    lines += ["", "## 파일별", "| 파일 | 항목 | 지적 |", "|---|---|---|"]
    lines += [f"| {k} | {v['items']} | {v['findings']} |" for k, v in s["by_file"].items()]
    lines += ["", "## 지적 목록", "| 심각도 | 규칙 | 위치 | 종류 | 내용 |", "|---|---|---|---|---|"]
    for f in s["findings"]:
        lines.append(
            f"| {f['severity']} | {f['rule']} {RULES[f['rule']]} | "
            f"{f['file']}:{f['line']} | {f['kind']} | {f['message']} |"
        )
    return "\n".join(lines) + "\n"
