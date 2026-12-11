# Stakeholder register (Markdown)

Copy this table into your project notes, or use `examples/blank.csv` if you
want the validator to check the register for you. One row per stakeholder.

Scoring: `power` and `interest` are integers from 1 to 5 (high = 4-5,
low = 1-3). High power + high interest = Manage closely; high power +
low interest = Keep satisfied; low power + high interest = Keep informed;
low power + low interest = Monitor. Engagement runs unaware < resistant <
neutral < supportive < leading. Attitude is supportive, neutral, or
resistant. Dates use YYYY-MM-DD.

| id | name | role | power | interest | attitude | current_engagement | desired_engagement | evidence | action | owner | due_date | review_date |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |  |  |  |  |  |  |

Rules of thumb the validator enforces on the CSV version:

- If desired engagement is higher than current engagement, the row needs
  an action, an owner, and a due date.
- A high-power (4-5) stakeholder with a resistant attitude needs an action.
- Manage closely stakeholders need a review date, and review dates should
  not be left in the past.
