"""Command-line interface for the stakeholder register validator."""

import argparse
import json
import sys
from datetime import date

from .core import QUADRANTS, BadInput, Result, parse_date, validate_csv


def build_parser():
    parser = argparse.ArgumentParser(
        prog="stakeholder-register",
        description=(
            "Validate a stakeholder register CSV: power/interest quadrants, "
            "engagement gaps, and missing actions, owners, and dates. "
            "Read-only and offline; Python standard library only."
        ),
        epilog=(
            "Exit codes: 0 = READY (warnings allowed), 1 = NOT READY "
            "(errors found), 2 = bad input (missing file, empty file or no "
            "data rows under a complete header, unreadable CSV, or invalid "
            "--today; a header missing required columns exits 1)."
        ),
    )
    parser.add_argument("csv", help="path to the stakeholder register CSV file")
    parser.add_argument(
        "--today",
        metavar="YYYY-MM-DD",
        default=None,
        help=(
            "date to check review_date staleness against "
            "(default: the current date)"
        ),
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the result as JSON (verdict, counts, errors, warnings, "
        "and quadrant summary)",
    )
    parser.add_argument(
        "--grid",
        action="store_true",
        help="also print the power/interest quadrant counts and names; "
        "with --json the quadrants are included in the JSON and stdout "
        "stays valid JSON",
    )
    return parser


def format_text(result, grid=False):
    lines = [
        "Verdict: %s" % result.verdict,
        "Stakeholders: %d" % result.stakeholder_count,
        "Errors: %d" % len(result.errors),
        "Warnings: %d" % len(result.warnings),
        "",
    ]
    if result.errors:
        lines.append("Errors (%d):" % len(result.errors))
        lines.extend("  - %s" % error for error in result.errors)
    else:
        lines.append("No errors.")
    lines.append("")
    if result.warnings:
        lines.append("Warnings (%d):" % len(result.warnings))
        lines.extend("  - %s" % warning for warning in result.warnings)
    else:
        lines.append("No warnings.")
    if grid:
        lines.append("")
        lines.append("Quadrants:")
        for quadrant_name, bands in QUADRANTS:
            entry = result.quadrants[quadrant_name]
            names = ", ".join(entry["names"]) if entry["names"] else "(none)"
            lines.append(
                "  %s (%s): %d - %s"
                % (quadrant_name, bands, entry["count"], names)
            )
    if result.verdict == "READY" and result.warnings:
        lines.append("")
        lines.append("READY with warnings: warnings do not block readiness.")
    return "\n".join(lines)


def format_json(result):
    payload = {
        "verdict": result.verdict,
        "stakeholders": result.stakeholder_count,
        "counts": {
            "stakeholders": result.stakeholder_count,
            "errors": len(result.errors),
            "warnings": len(result.warnings),
        },
        "errors": result.errors,
        "warnings": result.warnings,
        "quadrants": {
            name: {
                "count": result.quadrants[name]["count"],
                "names": result.quadrants[name]["names"],
            }
            for name, _ in QUADRANTS
        },
    }
    return json.dumps(payload, indent=2)


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.today is None:
        today = date.today()
    else:
        today = parse_date(args.today)
        if today is None:
            message = (
                "invalid --today '%s': use a real calendar date in "
                "YYYY-MM-DD format" % args.today
            )
            if args.json:
                print(format_json(Result(verdict="BAD INPUT", errors=[message])))
            else:
                print("Error: %s" % message, file=sys.stderr)
            return 2

    try:
        result = validate_csv(args.csv, today)
    except BadInput as exc:
        if args.json:
            print(format_json(Result(verdict="BAD INPUT", errors=[str(exc)])))
        else:
            print("Error: %s" % exc, file=sys.stderr)
        return 2

    if args.json:
        # --grid with --json: quadrants are already in the JSON payload,
        # so nothing extra is printed and stdout stays valid JSON.
        print(format_json(result))
    else:
        print(format_text(result, grid=args.grid))
    return 0 if result.verdict == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
