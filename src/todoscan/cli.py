from __future__ import annotations
import argparse
import sys
from datetime import date
from pathlib import Path

from .report import build_summary, to_json, to_markdown
from .rules import SEVERITY_ORDER
from .scanner import scan_dir


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="todoscan")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="디렉터리의 TODO/FIXME/HACK/XXX 집계")
    s.add_argument("dir")
    s.add_argument("--today", help="기준일 YYYY-MM-DD (기본: 오늘)")
    s.add_argument("--stale-days", type=int, default=90)
    s.add_argument("--format", choices=["md", "json"], default="md")
    s.add_argument("--fail-on", choices=["low", "medium", "high"], default=None)
    s.add_argument("--exclude", action="append", default=[],
                   help="제외 패턴(반복 가능). 'vendor/'는 디렉터리, '*.min.js'는 이름")
    args = p.parse_args(argv)

    try:
        today = date.fromisoformat(args.today) if args.today else date.today()
    except ValueError:
        print(f"오류: --today 형식이 잘못되었습니다: {args.today}", file=sys.stderr)
        return 2
    if args.stale_days < 0:
        print("오류: --stale-days는 0 이상이어야 합니다", file=sys.stderr)
        return 2
    root = Path(args.dir)
    if not root.is_dir():
        print(f"오류: 디렉터리가 아닙니다: {args.dir}", file=sys.stderr)
        return 2

    try:
        summary = build_summary(scan_dir(root, args.exclude), today, args.stale_days)
    except OSError as e:
        print(f"오류: 스캔을 완료할 수 없습니다: {e}", file=sys.stderr)
        return 2
    print(to_json(summary) if args.format == "json" else to_markdown(summary), end="")

    if args.fail_on:
        level = SEVERITY_ORDER[args.fail_on.upper()]
        if any(SEVERITY_ORDER[f["severity"]] >= level for f in summary["findings"]):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
