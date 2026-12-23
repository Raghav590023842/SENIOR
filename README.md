# SENIOR • Workforce Management System

A collaborative college project developed by Ranveer Singh Thind and Raghav Vij,
based on Ranveer Singh Thind's original SENIOR concept.
This standalone implementation was developed with OpenAI ChatGPT assistance.
It uses fictional examples and manual attendance. It has no biometric connector,
remote access, production database, or factory configuration.

## Run locally

Download the repository as a ZIP, extract it and open a terminal in the folder
containing app.py. Use a standard Python 3.10 or newer installation.

    python app.py

On macOS or Linux use python3 if needed. No pip installation is required.
The browser opens a loopback URL with a different port on each launch.
Keep the terminal open and press Ctrl+C there to stop the server.
Run one copy at a time on a trusted personal computer.

On first launch choose a unique demo password of at least ten characters.
Leave the sample box checked to populate three fictional employees for today.
Uncheck it for a blank workspace. Use Sign out when finished.

## Walkthrough

1. Add an employee under Employees with a daily rate of ₹800.
2. On Attendance, select the employee and enter 08:00 to 12:00.
3. Record a ₹75 advance for that person in Payments for the same month.
4. Open Salary & reports. Expect 4:00 regular hours, ₹400 earned and ₹325 left.
5. Download the monthly CSV. Switch months to see a separate statement.

## Calculation model

The daily rate covers 480 minutes. Only time overlapping 13:00–13:30 is
excluded. The first 480 paid minutes in a day are regular time. Any extra
minutes appear as overtime at the same demo rate. Total monthly earnings
are rounded half up to paise. Balance equals earnings less that month's
advances and salary payments. No shifts means zero earnings. There are no
holiday credits, carryovers, tax calculations or automatic absence entries.

## Design and limits

- app.py contains the loopback HTTP handler, HTML views, SQLite queries and pay functions.
- style.css supplies the responsive red sidebar and report tables.
- test_app.py runs in-memory tests including a local HTTP session. Run python -m unittest -v.
- SQLite stores admin, staff, shifts and payments in ~/.senior-college-v1/college.sqlite3
  outside the repository. Each OS account has its own database. Copies run by the
  same OS user share that college database. Passwords use salted PBKDF2.
- This teaching app uses a local, unencrypted database and a development HTTP server.
  Use fictional data only. Never expose the port to a network or upload the database,
  reports, passwords or production files. There is no password recovery.
- One same-day shift per employee per date. Names must be unique. Entries are
  append-only through the interface. The app supports one session and one active
  form at a time. Reload a stale page if a form expires.

## Academic use

This project was collaboratively developed by Ranveer Singh Thind and Raghav Vij
for academic and educational purposes, with assistance from OpenAI ChatGPT.
The original SENIOR concept is credited to Ranveer Singh Thind.
Possible extensions include audited corrections, multiple shifts and charts by department.

## Project contributors

- Ranveer Singh Thind
- Raghav Vij
