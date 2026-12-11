"""Validation logic for the stakeholder register template.

Python standard library only. Offline and read-only: the CSV file is
opened for reading and never modified.
"""

import csv
import re
from dataclasses import dataclass, field
from datetime import date

REQUIRED_COLUMNS = [
    "id",
    "name",
    "role",
    "power",
    "interest",
    "attitude",
    "current_engagement",
    "desired_engagement",
    "evidence",
    "action",
    "owner",
    "due_date",
    "review_date",
]

ATTITUDES = ("supportive", "neutral", "resistant")

# Engagement levels in ascending order: unaware < resistant < neutral
# < supportive < leading.
ENGAGEMENT_ORDER = {
    "unaware": 0,
    "resistant": 1,
    "neutral": 2,
    "supportive": 3,
    "leading": 4,
}

# Quadrant names in display order, with the power/interest bands that
# produce each one. High means 4-5, low means 1-3.
QUADRANTS = [
    ("Manage closely", "high power, high interest"),
    ("Keep satisfied", "high power, low interest"),
    ("Keep informed", "low power, high interest"),
    ("Monitor", "low power, low interest"),
]

_INTEGER_RE = re.compile(r"^[+-]?\d+$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class BadInput(Exception):
    """The input cannot be validated at all (exit code 2)."""


@dataclass
class Result:
    verdict: str  # "READY", "NOT READY", or "BAD INPUT"
    stakeholder_count: int = 0
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    quadrants: dict = field(default_factory=dict)

    def __post_init__(self):
        if not self.quadrants:
            self.quadrants = {
                name: {"count": 0, "names": []} for name, _ in QUADRANTS
            }


def parse_date(value):
    """Return a date for a strict YYYY-MM-DD real calendar date, else None."""
    if not _DATE_RE.match(value):
        return None
    try:
        return date(int(value[0:4]), int(value[5:7]), int(value[8:10]))
    except ValueError:
        return None


def quadrant_for(power, interest):
    """Return the quadrant name for valid power/interest scores (1-5)."""
    high_power = power >= 4
    high_interest = interest >= 4
    if high_power and high_interest:
        return "Manage closely"
    if high_power:
        return "Keep satisfied"
    if high_interest:
        return "Keep informed"
    return "Monitor"


def _label(row_number, stakeholder_id, name):
    parts = []
    if stakeholder_id:
        parts.append("id %s" % stakeholder_id)
    if name:
        parts.append("name %s" % name)
    if not parts:
        parts.append("no id or name")
    return "Row %d (%s)" % (row_number, ", ".join(parts))


def _issue(label, problem, fix):
    return "%s: %s. Fix: %s." % (label, problem, fix)


def _read_rows(path):
    """Read the CSV file and return (header, [(line_number, cells), ...]).

    Raises BadInput for a missing file, an unreadable file, or a file
    with no header row. Blank lines are skipped. A UTF-8 byte order
    mark is accepted (utf-8-sig).
    """
    try:
        handle = open(path, "r", encoding="utf-8-sig", newline="")
    except FileNotFoundError:
        raise BadInput("file not found: %s" % path)
    except IsADirectoryError:
        raise BadInput("path is a directory, not a CSV file: %s" % path)
    except OSError as exc:
        raise BadInput("cannot read file %s: %s" % (path, exc.strerror or exc))

    header = None
    rows = []
    with handle:
        reader = csv.reader(handle, strict=True)
        try:
            for cells in reader:
                line_number = reader.line_num
                if any("\x00" in cell for cell in cells):
                    raise BadInput(
                        "unreadable CSV in %s: line contains NUL byte" % path
                    )
                if not cells or all(cell.strip() == "" for cell in cells):
                    continue  # blank line
                if header is None:
                    header = cells
                else:
                    rows.append((line_number, cells))
        except csv.Error as exc:
            raise BadInput("unreadable CSV in %s: %s" % (path, exc))
        except UnicodeDecodeError:
            raise BadInput(
                "file is not valid UTF-8 text: %s "
                "(save the CSV as UTF-8 and try again)" % path
            )
    if header is None:
        raise BadInput("file is empty: %s (no header row found)" % path)
    return header, rows


def validate_csv(path, today):
    """Validate the stakeholder register at *path* as of *today* (a date).

    Returns a Result with verdict READY or NOT READY. Raises BadInput
    when the file cannot be validated at all.
    """
    header, rows = _read_rows(path)

    # Header names are matched case-insensitively, ignoring surrounding
    # spaces. Extra columns are ignored; if a column name repeats, the
    # first occurrence wins.
    column_index = {}
    for index, raw_name in enumerate(header):
        name = raw_name.strip().lower()
        if name and name not in column_index:
            column_index[name] = index

    missing_columns = [c for c in REQUIRED_COLUMNS if c not in column_index]
    if missing_columns:
        # Without every required column the rows cannot be checked
        # meaningfully, so only the missing columns are reported.
        errors = [
            "Missing required column '%s'. Fix: add a '%s' column to the "
            "header row." % (column, column)
            for column in missing_columns
        ]
        return Result(
            verdict="NOT READY",
            stakeholder_count=len(rows),
            errors=errors,
        )

    if not rows:
        raise BadInput(
            "no stakeholder rows found in %s: add at least one data row "
            "below the header" % path
        )

    def cell(cells, column):
        index = column_index[column]
        if index >= len(cells):
            return ""
        return cells[index].strip()

    errors = []
    warnings = []
    quadrants = {name: {"count": 0, "names": []} for name, _ in QUADRANTS}
    seen_ids = {}
    seen_names = {}

    for line_number, cells in rows:
        stakeholder_id = cell(cells, "id")
        name = cell(cells, "name")
        role = cell(cells, "role")
        attitude = cell(cells, "attitude").lower()
        current = cell(cells, "current_engagement").lower()
        desired = cell(cells, "desired_engagement").lower()
        evidence = cell(cells, "evidence")
        action = cell(cells, "action")
        owner = cell(cells, "owner")
        due_raw = cell(cells, "due_date")
        review_raw = cell(cells, "review_date")
        label = _label(line_number, stakeholder_id, name)

        if len(cells) > len(header):
            extra = len(cells) - len(header)
            errors.append(_issue(
                label,
                "row has %d extra field(s) beyond the %d header columns, "
                "often an unquoted comma" % (extra, len(header)),
                "quote fields that contain commas or remove the extra "
                "field(s)",
            ))

        if not stakeholder_id:
            errors.append(_issue(
                label, "id is empty",
                "give the stakeholder a unique id, for example S-01",
            ))
        elif stakeholder_id in seen_ids:
            errors.append(_issue(
                label,
                "duplicate id '%s' (first used on row %d)"
                % (stakeholder_id, seen_ids[stakeholder_id]),
                "give each stakeholder a unique id",
            ))
        else:
            seen_ids[stakeholder_id] = line_number

        if not name:
            errors.append(_issue(
                label, "name is empty",
                "enter the stakeholder's name",
            ))
        elif name.lower() in seen_names:
            errors.append(_issue(
                label,
                "duplicate name '%s' (case-insensitive match with row %d)"
                % (name, seen_names[name.lower()]),
                "merge the duplicate rows or correct the name so each "
                "stakeholder appears once",
            ))
        else:
            seen_names[name.lower()] = line_number

        scores = {}
        for column in ("power", "interest"):
            raw = cell(cells, column)
            if raw == "":
                errors.append(_issue(
                    label, "%s is missing" % column,
                    "enter an integer from 1 to 5 for %s" % column,
                ))
            elif not _INTEGER_RE.match(raw):
                errors.append(_issue(
                    label, "%s '%s' is not an integer" % (column, raw),
                    "enter an integer from 1 to 5 for %s" % column,
                ))
            elif not 1 <= int(raw) <= 5:
                errors.append(_issue(
                    label, "%s %s is outside 1-5" % (column, raw),
                    "enter an integer from 1 to 5 for %s" % column,
                ))
            else:
                scores[column] = int(raw)

        if attitude == "":
            errors.append(_issue(
                label, "attitude is missing",
                "use one of: supportive, neutral, resistant",
            ))
        elif attitude not in ATTITUDES:
            errors.append(_issue(
                label, "attitude '%s' is invalid" % attitude,
                "use one of: supportive, neutral, resistant",
            ))

        for column, value in (
            ("current_engagement", current),
            ("desired_engagement", desired),
        ):
            if value == "":
                errors.append(_issue(
                    label, "%s is missing" % column,
                    "use one of: unaware, resistant, neutral, supportive, "
                    "leading",
                ))
            elif value not in ENGAGEMENT_ORDER:
                errors.append(_issue(
                    label, "%s '%s' is invalid" % (column, value),
                    "use one of: unaware, resistant, neutral, supportive, "
                    "leading",
                ))

        due_date = None
        if due_raw:
            due_date = parse_date(due_raw)
            if due_date is None:
                errors.append(_issue(
                    label,
                    "due_date '%s' is not a valid YYYY-MM-DD calendar date"
                    % due_raw,
                    "use YYYY-MM-DD, for example 2027-01-15",
                ))
        review_date = None
        if review_raw:
            review_date = parse_date(review_raw)
            if review_date is None:
                errors.append(_issue(
                    label,
                    "review_date '%s' is not a valid YYYY-MM-DD calendar "
                    "date" % review_raw,
                    "use YYYY-MM-DD, for example 2027-01-15",
                ))

        engagements_valid = (
            current in ENGAGEMENT_ORDER and desired in ENGAGEMENT_ORDER
        )
        if engagements_valid and ENGAGEMENT_ORDER[desired] > ENGAGEMENT_ORDER[current]:
            missing = []
            if not action:
                missing.append("action")
            if not owner:
                missing.append("owner")
            if not due_raw:
                missing.append("due_date")
            if missing:
                errors.append(_issue(
                    label,
                    "engagement gap from %s to %s but missing %s"
                    % (current, desired, ", ".join(missing)),
                    "add the missing %s for the engagement gap, or lower "
                    "desired_engagement to %s"
                    % (", ".join(missing), current),
                ))

        if (
            scores.get("power", 0) >= 4
            and attitude == "resistant"
            and not action
        ):
            errors.append(_issue(
                label,
                "high power (%d) with resistant attitude but missing action"
                % scores["power"],
                "add an action to address the resistance, or correct power "
                "or attitude if they are wrong",
            ))

        quadrant = None
        if "power" in scores and "interest" in scores:
            quadrant = quadrant_for(scores["power"], scores["interest"])
            entry = quadrants[quadrant]
            entry["count"] += 1
            entry["names"].append(name or stakeholder_id or label)

        # Warnings: reported, but they never change the verdict.
        if not role:
            warnings.append(_issue(
                label, "role is empty",
                "add the stakeholder's role",
            ))
        if attitude in ("resistant", "supportive") and not evidence:
            warnings.append(_issue(
                label,
                "%s attitude with empty evidence" % attitude,
                "add the evidence behind this attitude",
            ))
        if engagements_valid and ENGAGEMENT_ORDER[desired] < ENGAGEMENT_ORDER[current]:
            warnings.append(_issue(
                label,
                "desired_engagement (%s) is lower than current_engagement "
                "(%s)" % (desired, current),
                "confirm this is intended, or raise desired_engagement",
            ))
        if quadrant == "Manage closely" and not review_raw:
            warnings.append(_issue(
                label,
                "Manage closely stakeholder has no review_date",
                "add a review_date",
            ))
        if review_date is not None and review_date < today:
            warnings.append(_issue(
                label,
                "review_date %s is before today (%s), so the review is stale"
                % (review_raw, today.isoformat()),
                "review this stakeholder and set a new review_date",
            ))

    return Result(
        verdict="NOT READY" if errors else "READY",
        stakeholder_count=len(rows),
        errors=errors,
        warnings=warnings,
        quadrants=quadrants,
    )
