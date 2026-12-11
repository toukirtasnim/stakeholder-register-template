"""Tests for the stakeholder register validator.

Run from the repository root:
    python3 -m unittest discover -s tests -v
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HEADER = (
    "id,name,role,power,interest,attitude,current_engagement,"
    "desired_engagement,evidence,action,owner,due_date,review_date"
)
TODAY = "2026-12-10"


def row(**overrides):
    """A clean, warning-free row; override fields to break one rule."""
    fields = {
        "id": "S-01",
        "name": "Maya Chen",
        "role": "Project sponsor",
        "power": "3",
        "interest": "3",
        "attitude": "neutral",
        "current_engagement": "neutral",
        "desired_engagement": "neutral",
        "evidence": "Attended the kickoff",
        "action": "",
        "owner": "",
        "due_date": "",
        "review_date": "2027-01-20",
    }
    fields.update(overrides)
    columns = HEADER.split(",")
    return ",".join(fields[column] for column in columns)


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "stakeholder_register", *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )


class ValidatorTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.csv_path = Path(self.tmp.name) / "register.csv"

    def write(self, text, encoding="utf-8"):
        self.csv_path.write_text(text, encoding=encoding)
        return str(self.csv_path)

    def validate(self, text, *extra_args):
        path = self.write(text)
        return run_cli(path, "--today", TODAY, *extra_args)

    def validate_rows(self, rows, *extra_args):
        return self.validate(HEADER + "\n" + "\n".join(rows) + "\n", *extra_args)


class TestReadyAndQuadrants(ValidatorTestCase):
    def test_clean_row_is_ready(self):
        result = self.validate_rows([row()])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Verdict: READY", result.stdout)
        self.assertIn("No errors.", result.stdout)
        self.assertIn("No warnings.", result.stdout)

    def test_quadrant_boundaries(self):
        # 4-5 is high, 1-3 is low, on both axes.
        rows = [
            row(id="S-01", name="Ann A", power="4", interest="4"),
            row(id="S-02", name="Bob B", power="5", interest="3"),
            row(id="S-03", name="Cat C", power="3", interest="5"),
            row(id="S-04", name="Dan D", power="3", interest="3"),
        ]
        result = self.validate_rows(rows, "--grid")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Manage closely (high power, high interest): 1 - Ann A",
                      result.stdout)
        self.assertIn("Keep satisfied (high power, low interest): 1 - Bob B",
                      result.stdout)
        self.assertIn("Keep informed (low power, high interest): 1 - Cat C",
                      result.stdout)
        self.assertIn("Monitor (low power, low interest): 1 - Dan D",
                      result.stdout)

    def test_grid_shows_none_for_empty_quadrants(self):
        result = self.validate_rows([row()], "--grid")
        self.assertIn("Manage closely (high power, high interest): 0 - (none)",
                      result.stdout)

    def test_case_insensitive_attitude_and_engagement(self):
        result = self.validate_rows([row(
            attitude="Supportive",
            current_engagement="NEUTRAL",
            desired_engagement="Supportive",
            action="Send the update",
            owner="Alex Morgan",
            due_date="2027-01-15",
        )])
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_extra_columns_are_ignored(self):
        text = HEADER + ",notes\n" + row() + ",Likes short updates\n"
        result = self.validate(text)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_blank_lines_are_skipped(self):
        text = "\n" + HEADER + "\n\n" + row() + "\n\n"
        result = self.validate(text)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Stakeholders: 1", result.stdout)

    def test_bom_and_header_case_and_spaces(self):
        header = HEADER.upper().replace(",", " , ")
        text = header + "\n" + row() + "\n"
        path = self.write(text, encoding="utf-8-sig")
        result = run_cli(path, "--today", TODAY)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_values_are_trimmed(self):
        result = self.validate_rows([row(name="  Maya Chen  ", power=" 3 ")])
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_leap_day_is_a_real_date(self):
        result = self.validate_rows([row(review_date="2028-02-29")])
        self.assertEqual(result.returncode, 0, result.stdout)


class TestErrors(ValidatorTestCase):
    def assert_not_ready(self, result, *needles):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Verdict: NOT READY", result.stdout)
        for needle in needles:
            self.assertIn(needle, result.stdout)

    def test_missing_required_column(self):
        header = HEADER.replace(",owner", "")
        fields = row().split(",")
        del fields[HEADER.split(",").index("owner")]
        text = header + "\n" + ",".join(fields) + "\n"
        result = self.validate(text)
        self.assert_not_ready(result, "Missing required column 'owner'")

    def test_empty_id_and_name(self):
        result = self.validate_rows([row(id="", name="")])
        self.assert_not_ready(result, "id is empty", "name is empty")

    def test_duplicate_id(self):
        rows = [row(), row(name="Other Person")]
        result = self.validate_rows(rows)
        self.assert_not_ready(result, "duplicate id 'S-01'")

    def test_duplicate_name_case_insensitive(self):
        rows = [row(), row(id="S-02", name="maya chen")]
        result = self.validate_rows(rows)
        self.assert_not_ready(result, "duplicate name 'maya chen'")

    def test_power_and_interest_rules(self):
        bad_values = ["", "high", "3.5", "0", "6", "-1"]
        for column in ("power", "interest"):
            for value in bad_values:
                with self.subTest(column=column, value=value):
                    result = self.validate_rows([row(**{column: value})])
                    self.assertEqual(result.returncode, 1, result.stdout)
                    self.assertIn(column, result.stdout)

    def test_invalid_attitude_and_missing_attitude(self):
        for value in ("hostile", ""):
            with self.subTest(attitude=value):
                result = self.validate_rows([row(attitude=value)])
                self.assert_not_ready(
                    result, "use one of: supportive, neutral, resistant")

    def test_invalid_engagement_and_missing_engagement(self):
        for column in ("current_engagement", "desired_engagement"):
            for value in ("engaged", ""):
                with self.subTest(column=column, value=value):
                    result = self.validate_rows([row(**{column: value})])
                    self.assert_not_ready(
                        result,
                        "use one of: unaware, resistant, neutral, "
                        "supportive, leading",
                    )

    def test_engagement_gap_missing_each_required_field(self):
        gap = dict(current_engagement="neutral",
                   desired_engagement="supportive")
        cases = [
            (dict(action="", owner="Alex Morgan", due_date="2027-01-15"),
             "missing action"),
            (dict(action="Send update", owner="", due_date="2027-01-15"),
             "missing owner"),
            (dict(action="Send update", owner="Alex Morgan", due_date=""),
             "missing due_date"),
            (dict(action="", owner="", due_date=""),
             "missing action, owner, due_date"),
        ]
        for fields, needle in cases:
            with self.subTest(needle=needle):
                result = self.validate_rows([row(**gap, **fields)])
                self.assert_not_ready(
                    result, "engagement gap from neutral to supportive", needle)

    def test_engagement_gap_with_action_owner_and_due_date_is_ready(self):
        result = self.validate_rows([row(
            current_engagement="unaware",
            desired_engagement="leading",
            action="Run the briefing series",
            owner="Alex Morgan",
            due_date="2027-01-15",
        )])
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_high_power_resistant_without_action(self):
        for power in ("4", "5"):
            with self.subTest(power=power):
                result = self.validate_rows([row(
                    power=power, attitude="resistant", action="")])
                self.assert_not_ready(
                    result, "high power (%s) with resistant attitude" % power)

    def test_high_power_resistant_with_action_is_ready(self):
        result = self.validate_rows([row(
            power="5", attitude="resistant",
            action="Walk through the cost breakdown")])
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_low_power_resistant_without_action_is_ready(self):
        result = self.validate_rows([row(power="3", attitude="resistant")])
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_invalid_dates(self):
        for column in ("due_date", "review_date"):
            for value in ("15/01/2027", "2027-1-5", "2026-02-30",
                          "2027-13-01", "soon"):
                with self.subTest(column=column, value=value):
                    result = self.validate_rows([row(**{column: value})])
                    self.assert_not_ready(
                        result,
                        "%s '%s' is not a valid YYYY-MM-DD calendar date"
                        % (column, value),
                    )

    def test_extra_fields_in_row(self):
        result = self.validate_rows([row() + ",surprise"])
        self.assert_not_ready(result, "extra field(s)")

    def test_error_names_row_id_and_fix(self):
        result = self.validate_rows([row(power="9")])
        self.assert_not_ready(
            result, "Row 2 (id S-01, name Maya Chen)", "Fix:")


class TestWarnings(ValidatorTestCase):
    def assert_ready_with_warning(self, result, needle):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Verdict: READY", result.stdout)
        self.assertIn(needle, result.stdout)
        self.assertIn("warnings do not block readiness", result.stdout)

    def test_stale_review_date(self):
        result = self.validate_rows([row(review_date="2026-12-09")])
        self.assert_ready_with_warning(result, "review is stale")

    def test_review_date_equal_to_today_is_not_stale(self):
        result = self.validate_rows([row(review_date=TODAY)])
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("No warnings.", result.stdout)

    def test_manage_closely_without_review_date(self):
        result = self.validate_rows([row(
            power="5", interest="5", review_date="")])
        self.assert_ready_with_warning(
            result, "Manage closely stakeholder has no review_date")

    def test_desired_lower_than_current(self):
        result = self.validate_rows([row(
            current_engagement="supportive",
            desired_engagement="neutral")])
        self.assert_ready_with_warning(
            result, "desired_engagement (neutral) is lower than "
                    "current_engagement (supportive)")

    def test_resistant_or_supportive_without_evidence(self):
        for attitude in ("resistant", "supportive"):
            with self.subTest(attitude=attitude):
                result = self.validate_rows([row(
                    attitude=attitude, evidence="")])
                self.assert_ready_with_warning(
                    result, "%s attitude with empty evidence" % attitude)

    def test_neutral_without_evidence_has_no_warning(self):
        result = self.validate_rows([row(attitude="neutral", evidence="")])
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("No warnings.", result.stdout)

    def test_empty_role(self):
        result = self.validate_rows([row(role="")])
        self.assert_ready_with_warning(result, "role is empty")


class TestBadInput(ValidatorTestCase):
    def assert_bad_input(self, result):
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_missing_file(self):
        result = run_cli(str(Path(self.tmp.name) / "nope.csv"),
                         "--today", TODAY)
        self.assert_bad_input(result)
        self.assertIn("file not found", result.stderr)

    def test_directory_path(self):
        result = run_cli(self.tmp.name, "--today", TODAY)
        self.assert_bad_input(result)
        self.assertIn("directory", result.stderr)

    def test_empty_file(self):
        result = self.validate("")
        self.assert_bad_input(result)
        self.assertIn("file is empty", result.stderr)

    def test_header_only_file(self):
        result = self.validate(HEADER + "\n")
        self.assert_bad_input(result)
        self.assertIn("no stakeholder rows", result.stderr)

    def test_unreadable_csv_unclosed_quote(self):
        result = self.validate(HEADER + '\nS-01,"Maya Chen\n')
        self.assert_bad_input(result)
        self.assertIn("unreadable CSV", result.stderr)

    def test_unreadable_csv_nul_byte(self):
        path = Path(self.tmp.name) / "nul.csv"
        path.write_bytes((HEADER + "\n").encode() + b"S-01,Maya\x00Chen\n")
        result = run_cli(str(path), "--today", TODAY)
        self.assert_bad_input(result)

    def test_non_utf8_file(self):
        path = Path(self.tmp.name) / "latin.csv"
        path.write_bytes((HEADER + "\n").encode() + b"S-01,Ren\xe9e\n")
        result = run_cli(str(path), "--today", TODAY)
        self.assert_bad_input(result)
        self.assertIn("UTF-8", result.stderr)

    def test_invalid_today(self):
        path = self.write(HEADER + "\n" + row() + "\n")
        for value in ("10-12-2026", "2026-02-30", "today"):
            with self.subTest(today=value):
                result = run_cli(path, "--today", value)
                self.assert_bad_input(result)
                self.assertIn("invalid --today", result.stderr)

    def test_invalid_today_with_json_stays_valid_json(self):
        path = self.write(HEADER + "\n" + row() + "\n")
        result = run_cli(path, "--today", "nope", "--json")
        self.assert_bad_input(result)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["verdict"], "BAD INPUT")

    def test_missing_file_with_json_stays_valid_json(self):
        result = run_cli(str(Path(self.tmp.name) / "nope.csv"), "--json")
        self.assert_bad_input(result)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["verdict"], "BAD INPUT")
        self.assertEqual(payload["counts"]["stakeholders"], 0)


class TestJsonAndGrid(ValidatorTestCase):
    def test_json_structure(self):
        rows = [
            row(),
            row(id="S-02", name="Bob B", power="5", interest="5"),
        ]
        result = self.validate_rows(rows, "--json")
        self.assertEqual(result.returncode, 0, result.stdout)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["verdict"], "READY")
        self.assertEqual(payload["counts"],
                         {"stakeholders": 2, "errors": 0, "warnings": 0})
        self.assertEqual(payload["errors"], [])
        self.assertEqual(payload["warnings"], [])
        self.assertEqual(payload["quadrants"]["Manage closely"],
                         {"count": 1, "names": ["Bob B"]})
        self.assertEqual(payload["quadrants"]["Monitor"]["count"], 1)

    def test_json_not_ready(self):
        result = self.validate_rows([row(power="9")], "--json")
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["verdict"], "NOT READY")
        self.assertEqual(payload["counts"]["errors"], 1)

    def test_json_and_grid_together_stays_valid_json(self):
        result = self.validate_rows([row()], "--json", "--grid")
        self.assertEqual(result.returncode, 0, result.stdout)
        payload = json.loads(result.stdout)  # must not raise
        self.assertIn("quadrants", payload)
        self.assertNotIn("Quadrants:", result.stdout)


class TestCliSurface(ValidatorTestCase):
    def test_help(self):
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)
        self.assertIn("--today", result.stdout)
        self.assertIn("--json", result.stdout)
        self.assertIn("--grid", result.stdout)
        self.assertIn("Exit codes:", result.stdout)

    def test_wrapper_via_python_interpreter(self):
        # Invoked through sys.executable so the test passes on a raw clone
        # where the wrapper may not have its executable bit set.
        path = self.write(HEADER + "\n" + row() + "\n")
        result = subprocess.run(
            [sys.executable, str(REPO_ROOT / "stakeholder-register"),
             path, "--today", TODAY],
            cwd=str(REPO_ROOT), capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Verdict: READY", result.stdout)

    def test_validator_is_read_only(self):
        text = HEADER + "\n" + row() + "\n"
        path = self.write(text)
        before = Path(path).read_bytes()
        result = run_cli(path, "--today", TODAY)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(Path(path).read_bytes(), before)

    def test_example_csv_is_ready(self):
        result = run_cli("examples/example.csv", "--today", TODAY)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Verdict: READY", result.stdout)
        self.assertIn("Stakeholders: 6", result.stdout)

    def test_broken_csv_is_not_ready_with_two_errors(self):
        result = run_cli("examples/broken.csv", "--today", TODAY)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("Verdict: NOT READY", result.stdout)
        self.assertIn("Errors: 2", result.stdout)
        self.assertIn("engagement gap", result.stdout)
        self.assertIn("high power (5) with resistant attitude", result.stdout)

    def test_blank_csv_is_bad_input_until_rows_are_added(self):
        result = run_cli("examples/blank.csv", "--today", TODAY)
        self.assertEqual(result.returncode, 2)
        self.assertIn("no stakeholder rows", result.stderr)


if __name__ == "__main__":
    unittest.main()
