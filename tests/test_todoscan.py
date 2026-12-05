import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from todoscan.cli import main  # noqa: E402
from todoscan.parser import extract_comments, parse_file, parse_tag  # noqa: E402
from todoscan.report import build_summary  # noqa: E402
from todoscan.rules import evaluate  # noqa: E402
from todoscan.scanner import is_excluded, scan_dir  # noqa: E402

SAMPLES = ROOT / "samples" / "code"
TODAY = date(2026, 12, 2)


def run_cli(*argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        code = main(list(argv))
    return code, buf.getvalue()


class TestParser(unittest.TestCase):
    def test_tag_full(self):
        t = parse_tag(" TODO(kim, 2026-01-15): 캐시 처리 #101")
        self.assertEqual(t["kind"], "TODO")
        self.assertEqual(t["author"], "kim")
        self.assertEqual(t["date"], "2026-01-15")
        self.assertFalse(t["date_invalid"])
        self.assertEqual(t["issue"], "#101")

    def test_tag_without_parens(self):
        t = parse_tag(" HACK: 임시")
        self.assertEqual((t["author"], t["date"], t["issue"]), (None, None, None))

    def test_date_only_in_parens(self):
        t = parse_tag(" TODO(2026-11-30): x")
        self.assertIsNone(t["author"])
        self.assertEqual(t["date"], "2026-11-30")

    def test_invalid_date_flagged(self):
        self.assertTrue(parse_tag(" FIXME(a, 2026-02-30): x")["date_invalid"])

    def test_tag_must_start_comment(self):
        self.assertIsNone(parse_tag(" 이 함수는 TODO 를 처리한다"))
        self.assertIsNone(parse_tag(" TODOLIST 정리"))

    def test_jira_style_issue(self):
        self.assertEqual(parse_tag(" TODO(a, 2026-01-01): x ABC-12")["issue"], "ABC-12")

    def test_string_literal_is_not_comment(self):
        self.assertEqual(extract_comments(['x = "# TODO nope"'], ".py"), [])
        self.assertEqual(extract_comments(['s = "// TODO nope"'], ".js"), [])

    def test_trailing_comment(self):
        out = extract_comments(["x = 1  # TODO: a"], ".py")
        self.assertEqual(out, [(1, " TODO: a")])

    def test_block_comment_multiline(self):
        lines = ["/*", " * TODO(a, 2026-01-01): in block", " */", "int x;"]
        items = parse_file("f.js", "\n".join(lines), ".js")
        self.assertEqual([(i.line, i.kind) for i in items], [(2, "TODO")])

    def test_sql_comment_marker(self):
        self.assertEqual(len(parse_file("a.sql", "-- TODO(a, 2026-01-01): x", ".sql")), 1)

    def test_unknown_ext(self):
        self.assertEqual(extract_comments(["# TODO x"], ".txt"), [])


class TestRules(unittest.TestCase):
    def item(self, text):
        return parse_file("f.py", "# " + text, ".py")[0]

    def rules(self, text, stale=90):
        return {f.rule: f.severity for f in evaluate(self.item(text), TODAY, stale)}

    def test_stale_boundary(self):
        # 2026-12-02 - 90일 = 2026-09-03: 정확히 90일은 지적 안 함, 91일은 지적
        self.assertNotIn("TS001", self.rules("TODO(a, 2026-09-03): x #1"))
        self.assertIn("TS001", self.rules("TODO(a, 2026-09-02): x #1"))

    def test_stale_severity_by_kind(self):
        self.assertEqual(self.rules("FIXME(a, 2026-01-01): x #1")["TS001"], "HIGH")
        self.assertEqual(self.rules("HACK(a, 2026-01-01): x #1")["TS001"], "HIGH")
        self.assertEqual(self.rules("TODO(a, 2026-01-01): x #1")["TS001"], "MEDIUM")
        self.assertEqual(self.rules("XXX(a, 2026-01-01): x #1")["TS001"], "MEDIUM")

    def test_custom_stale_days(self):
        self.assertIn("TS001", self.rules("TODO(a, 2026-11-20): x #1", stale=10))
        self.assertNotIn("TS001", self.rules("TODO(a, 2026-11-20): x #1", stale=30))

    def test_missing_fields(self):
        r = self.rules("TODO: x")
        self.assertEqual(set(r), {"TS002", "TS003", "TS004"})

    def test_invalid_date_has_no_ts004(self):
        r = self.rules("TODO(a, 2026-02-30): x #1")
        self.assertEqual(set(r), {"TS005"})

    def test_future_date_not_stale(self):
        self.assertEqual(self.rules("TODO(a, 2027-01-01): x #1"), {})

    def test_clean_item(self):
        self.assertEqual(self.rules("TODO(a, 2026-11-30): x #1"), {})


class TestExclude(unittest.TestCase):
    def test_dir_pattern(self):
        self.assertTrue(is_excluded("vendor", True, ["vendor/"]))
        self.assertTrue(is_excluded("a/vendor/x.js", False, ["vendor/"]))
        self.assertFalse(is_excluded("vendor.js", False, ["vendor/"]))

    def test_name_glob(self):
        self.assertTrue(is_excluded("a/b/app.min.js", False, ["*.min.js"]))
        self.assertFalse(is_excluded("a/b/app.js", False, ["*.min.js"]))


class TestSamples(unittest.TestCase):
    def summary(self, exclude=None):
        return build_summary(scan_dir(SAMPLES, exclude), TODAY, 90)

    def test_counts_with_vendor_excluded(self):
        s = self.summary(["vendor/"])
        self.assertEqual((s["files_scanned"], s["files_skipped"]), (5, 1))
        self.assertEqual((s["items_total"], s["findings_total"]), (11, 14))
        self.assertEqual(s["by_severity"], {"HIGH": 1, "MEDIUM": 4, "LOW": 9})
        self.assertEqual(s["by_rule"], {"TS001": 5, "TS002": 4, "TS003": 2, "TS004": 2, "TS005": 1})
        self.assertEqual(s["by_kind"], {"FIXME": 3, "HACK": 1, "TODO": 6, "XXX": 1})
        self.assertEqual(s["by_author"]["(작성자 없음)"], 2)
        self.assertEqual(s["by_author"]["kim"], 3)

    def test_vendor_included_when_not_excluded(self):
        s = self.summary()
        self.assertEqual((s["items_total"], s["findings_total"], s["files_scanned"]), (12, 16, 6))
        self.assertIn("vendor/lib.js", s["by_file"])

    def test_strings_not_counted(self):
        s = self.summary(["vendor/"])
        self.assertEqual(s["by_file"]["app.py"]["items"], 4)  # 문자열 속 TODO 제외

    def test_deterministic(self):
        a = json.dumps(self.summary(["vendor/"]), ensure_ascii=False)
        b = json.dumps(self.summary(["vendor/"]), ensure_ascii=False)
        self.assertEqual(a, b)

    def test_findings_sorted_by_severity(self):
        sev = [f["severity"] for f in self.summary(["vendor/"])["findings"]]
        self.assertEqual(sev[0], "HIGH")
        self.assertEqual(sev, sorted(sev, key=lambda x: -{"LOW": 1, "MEDIUM": 2, "HIGH": 3}[x]))


class TestCli(unittest.TestCase):
    base = ["scan", str(SAMPLES), "--today", "2026-12-02", "--exclude", "vendor/"]

    def test_json_output_schema(self):
        code, out = run_cli(*self.base, "--format", "json")
        self.assertEqual(code, 0)
        d = json.loads(out)
        for key in ("today", "stale_days", "files_scanned", "files_skipped", "items_total",
                    "findings_total", "by_severity", "by_rule", "by_kind", "by_author",
                    "by_file", "findings"):
            self.assertIn(key, d)
        self.assertEqual(set(d["findings"][0]),
                         {"rule", "severity", "file", "line", "kind", "message"})

    def test_markdown_output(self):
        code, out = run_cli(*self.base)
        self.assertEqual(code, 0)
        self.assertIn("# TodoScan 리포트", out)
        self.assertIn("TS001", out)

    def test_fail_on_levels(self):
        self.assertEqual(run_cli(*self.base, "--fail-on", "high")[0], 1)
        self.assertEqual(run_cli(*self.base, "--fail-on", "low")[0], 1)

    def test_fail_on_high_passes_when_no_high(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.py").write_text("# TODO(a, 2026-01-01): x #1\n", encoding="utf-8")
            args = ["scan", d, "--today", "2026-12-02"]
            self.assertEqual(run_cli(*args, "--fail-on", "high")[0], 0)
            self.assertEqual(run_cli(*args, "--fail-on", "medium")[0], 1)

    def test_no_fail_on_returns_zero(self):
        self.assertEqual(run_cli(*self.base)[0], 0)

    def test_stale_days_option(self):
        _, out = run_cli(*self.base, "--format", "json", "--stale-days", "400")
        self.assertNotIn("TS001", json.loads(out)["by_rule"])

    def test_bad_dir_and_date(self):
        self.assertEqual(run_cli("scan", str(ROOT / "nope"))[0], 2)
        self.assertEqual(run_cli("scan", str(SAMPLES), "--today", "2026-13-01")[0], 2)
        self.assertEqual(run_cli("scan", str(SAMPLES), "--stale-days", "-1")[0], 2)

    def test_binary_file_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.py").write_bytes(b"# TODO: x\x00\x01")
            r = scan_dir(d)
            self.assertEqual((r.files_scanned, r.files_skipped, len(r.items)), (0, 1, 0))

    # 파일명이 스캔 폴더 안에 있어도 링크의 실제 대상은 밖에 있을 수 있다. 보고서가 지정 범위 밖의 내용을 읽지 않는지 확인한다.
    def test_symlink_outside_scan_root_is_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "repo"
            root.mkdir()
            outside = Path(d) / "outside.py"
            outside.write_text("# TODO: outside source tree\n", encoding="utf-8")
            try:
                (root / "pointer.py").symlink_to(outside)
            except (OSError, NotImplementedError) as err:
                self.skipTest(f"symlinks unavailable: {err}")
            code, out = run_cli("scan", str(root), "--format", "json")
            self.assertEqual(code, 0)
            summary = json.loads(out)
            self.assertEqual((summary["files_scanned"], summary["files_skipped"], summary["items_total"]),
                             (0, 1, 0))

    def test_default_excludes(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "node_modules").mkdir()
            Path(d, "node_modules", "x.js").write_text("// TODO: x\n", encoding="utf-8")
            Path(d, "a.py").write_text("# TODO: y\n", encoding="utf-8")
            r = scan_dir(d)
            self.assertEqual([i.file for i in r.items], ["a.py"])


if __name__ == "__main__":
    unittest.main()
