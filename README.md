# Stakeholder register template

A free stakeholder register template — automated Excel workbook with dashboard, plus CSV and Markdown — with a validator that checks your power/interest quadrants, engagement gaps, and missing actions, owners, and dates — and gives a clear **READY / NOT READY** verdict. Python 3 standard library only, offline, read-only, nothing to install.

Static templates give you blank columns and leave the checking to you. This one also catches the rows that usually slip through: a stakeholder you want to move from neutral to supportive with no action, owner, or due date; a high-power resistant stakeholder with no plan; a review date left in the past. Every row problem names the row and the exact fix.

The example register is fictional, so you can see a finished one — and a deliberately broken one — before you write your own.

## Prefer Excel? Start here

Download **stakeholder-register-template.xlsx** — no sign-up, no macros.

- **Dashboard:** live KPI tiles (stakeholders, manage-closely, engagement gaps, flagged rows, high-power resistant, overdue reviews) and a power/interest quadrant chart that update as you type.
- **Register:** power/interest 1-5 validation, attitude and engagement dropdowns, auto quadrant / gap / flag columns that turn red when a gap has no action, owner or due date — the same rules the validator checks.
- **Instructions:** how to fill it in, with the fictional worked example already loaded.

CSV and Markdown below are for the command-line validator and version control.

## Quickstart — value in 5 minutes

```sh
git clone https://github.com/toukirtasnim/stakeholder-register-template.git
cd stakeholder-register-template
chmod +x stakeholder-register   # optional: enables ./stakeholder-register
python3 -m stakeholder_register examples/example.csv --today 2026-12-10 --grid
```

Output:

```text
Verdict: READY
Stakeholders: 6
Errors: 0
Warnings: 0

No errors.

No warnings.

Quadrants:
  Manage closely (high power, high interest): 2 - Maya Chen, Sara Lindqvist
  Keep satisfied (high power, low interest): 1 - Daniel Okafor
  Keep informed (low power, high interest): 2 - Priya Nair, Ben Carter
  Monitor (low power, low interest): 1 - Tom Alvarez
```

Exit code 0. The `--today` date is pinned here so the example output never changes; leave it out and the validator uses the current date.

Now the deliberately broken register — an engagement gap with no action, and a high-power resistant stakeholder with no action:

```sh
python3 -m stakeholder_register examples/broken.csv --today 2026-12-10
```

```text
Verdict: NOT READY
Stakeholders: 3
Errors: 2
Warnings: 0

Errors (2):
  - Row 2 (id S-01, name Priya Nair): engagement gap from neutral to supportive but missing action. Fix: add the missing action for the engagement gap, or lower desired_engagement to neutral.
  - Row 3 (id S-02, name Daniel Okafor): high power (5) with resistant attitude but missing action. Fix: add an action to address the resistance, or correct power or attitude if they are wrong.

No warnings.
```

Exit code 1.

## Make it yours

1. Copy `examples/blank.csv` (header only) — `cp examples/blank.csv my-register.csv` — and add one row per stakeholder — or copy `examples/example.csv` and replace its rows. Prefer notes over spreadsheets? `TEMPLATE.md` is the same register as a Markdown table.
2. Score `power` and `interest` from 1 to 5, set attitude and engagement, and fill in action, owner, and dates where the rules below require them.
3. Run the validator before your stakeholder review. Fix every error it names, or record the register as NOT READY.

```sh
python3 -m stakeholder_register my-register.csv
./stakeholder-register my-register.csv --grid   # after the chmod +x above
python3 -m stakeholder_register my-register.csv --json
```

Note: `examples/blank.csv` on its own exits with code 2 ("no stakeholder rows found") — it is a template to copy, and the validator only checks registers with at least one stakeholder row.

## Columns

| Column | What goes in it |
|---|---|
| `id` | Unique ID per stakeholder, for example `S-01`. Required, no duplicates. |
| `name` | Stakeholder name. Required, no duplicates (case-insensitive). |
| `role` | Their role. Empty is a warning. |
| `power` | Integer 1-5: how much they can affect the project. |
| `interest` | Integer 1-5: how much the project affects or interests them. |
| `attitude` | `supportive`, `neutral`, or `resistant`. |
| `current_engagement` | Where they are now (see engagement order below). |
| `desired_engagement` | Where you need them to be. |
| `evidence` | What the attitude is based on. Empty with a supportive or resistant attitude is a warning. |
| `action` | Next engagement action. Required for engagement gaps and high-power resistant stakeholders. |
| `owner` | Who owns the action. Required for engagement gaps. |
| `due_date` | Action due date, `YYYY-MM-DD`. Required for engagement gaps. |
| `review_date` | When to review this stakeholder again, `YYYY-MM-DD`. |

## Rules the validator enforces

**Quadrants.** Power and interest are integers from 1 to 5. High means 4-5, low means 1-3.

- High power, high interest: **Manage closely**
- High power, low interest: **Keep satisfied**
- Low power, high interest: **Keep informed**
- Low power, low interest: **Monitor**

|  | Low interest (1-3) | High interest (4-5) |
|---|---|---|
| **High power (4-5)** | Keep satisfied | Manage closely |
| **Low power (1-3)** | Monitor | Keep informed |

**Engagement order.** unaware < resistant < neutral < supportive < leading. Attitude and engagement values are case-insensitive and are normalised to lower case; header names are also matched case-insensitively, values are trimmed of surrounding spaces, blank lines are skipped, and a UTF-8 byte order mark (BOM) is accepted. Extra columns are ignored, so you can keep your own notes column; a row with more fields than the header is an error, since that usually means an unquoted comma.

**Errors — verdict NOT READY, exit code 1:**

- A required column is missing (only the missing columns are reported; rows are not checked until the header is complete)
- Empty `id` or empty `name`
- Duplicate `id`, or duplicate `name` ignoring case
- `power` or `interest` missing, not an integer, or outside 1-5
- Invalid `attitude` (must be supportive, neutral, or resistant) or invalid engagement value
- Engagement gap — desired engagement higher than current — with a missing action, owner, or due date
- High power (4-5) with a resistant attitude and a missing action
- `due_date` or `review_date` present but not a real calendar date in `YYYY-MM-DD` format

**Warnings — reported, but the verdict can still be READY:**

- `review_date` before today (stale review; `--today` sets the comparison date)
- Manage closely stakeholder with no `review_date`
- Desired engagement lower than current engagement
- Resistant or supportive attitude with empty `evidence`
- Empty `role`

**Exit codes:**

- `0` — READY. Warnings are allowed and do not block readiness.
- `1` — NOT READY. At least one error above.
- `2` — Bad input: missing file, empty file or no data rows under a complete header, unreadable CSV, or an invalid `--today` date. A header missing required columns is reported first as NOT READY (exit 1), even with no data rows.

**JSON and grid.** `--json` prints the verdict, counts, errors, warnings, and a quadrant summary (count and names per quadrant) as JSON. `--grid` prints the quadrant counts and names in the text output. Used together, `--json --grid` keeps stdout as valid JSON with the quadrants included in the JSON — no extra text is printed. Bad input with `--json` also prints valid JSON, with verdict `BAD INPUT`.

```sh
python3 -m stakeholder_register examples/example.csv --today 2026-12-10 --json
```

```json
{
  "verdict": "READY",
  "stakeholders": 6,
  "counts": {
    "stakeholders": 6,
    "errors": 0,
    "warnings": 0
  },
  "errors": [],
  "warnings": [],
  "quadrants": {
    "Manage closely": {
      "count": 2,
      "names": [
        "Maya Chen",
        "Sara Lindqvist"
      ]
    },
    "Keep satisfied": {
      "count": 1,
      "names": [
        "Daniel Okafor"
      ]
    },
    "Keep informed": {
      "count": 2,
      "names": [
        "Priya Nair",
        "Ben Carter"
      ]
    },
    "Monitor": {
      "count": 1,
      "names": [
        "Tom Alvarez"
      ]
    }
  }
}
```

## FAQ

**What is the difference between power and interest?**
Power is how much the stakeholder can affect the project — approve it, block it, fund it, staff it. Interest is how much the project affects them, or how closely they follow it. A finance lead who can stop the budget but rarely attends updates is high power, low interest. A support team lead whose team will use the result daily is low power, high interest.

**What do I do with each quadrant?**
Manage closely: involve them in decisions and review them often. Keep satisfied: keep them informed enough that they never feel surprised, without flooding them. Keep informed: regular updates, and use their feedback — they often spot problems early. Monitor: light-touch updates, and re-check their scores if the project changes.

**How often should I review the register?**
A practical rhythm: review Manage closely stakeholders at every steering or status meeting, and the whole register whenever scope, sponsor, or timeline changes. The validator helps by warning when a review date has passed and when a Manage closely stakeholder has no review date at all — set `review_date` to your next review and the stale check does the rest.

**Can I use this in Excel?**
Yes. The template is a CSV file, and the CSV opens in Excel as a spreadsheet you can edit. When you save, keep it as CSV (UTF-8) so the validator can read it, and keep dates in `YYYY-MM-DD` form — if Excel reformats a date, the validator will flag it as an error and name the row.

**What does READY actually mean?**
The register is complete and internally consistent under the rules above: no missing actions for gaps, no duplicate people, no badly formatted dates. Warnings may still be listed. READY does not mean your scores are right — see Limits.

## Limits

- The validator checks consistency, not judgement. Power, interest, attitude, and engagement scores are your assessment; it cannot tell you a score is wrong, only that a row breaks a rule.
- A past `due_date` is not flagged. Only `review_date` staleness is checked, against `--today` or the current date.
- Duplicate names are an error even if two different people share a name. Distinguish them in the `name` field, for example by adding their team.
- One CSV file at a time, UTF-8 text. The template is CSV and Markdown only; there is no spreadsheet workbook file in this repo.
- Read-only and offline: the validator never edits your file, sends reminders, or contacts anyone.

## Files

- `examples/blank.csv` — blank register (header only) to copy
- `examples/example.csv` — fictional finished register, READY
- `examples/broken.csv` — fictional broken register, NOT READY
- `TEMPLATE.md` — the register as a Markdown table
- `stakeholder_register/` — the validator package (`python3 -m stakeholder_register`)
- `stakeholder-register` — wrapper script for `./stakeholder-register`
- `tests/` — test suite: `python3 -m unittest discover -s tests -v`

## License

MIT — see `LICENSE`.
