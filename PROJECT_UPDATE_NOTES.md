# DoubtSpace update notes

## Included changes
- Course codes are validated against department short forms (CSE, ME, EEE, CE, ENG, BBA) and semester pattern (11, 12, 21, 22, 31, 32, 41, 42) plus exactly two sequence digits.
- Questions require a course belonging to the selected department and semester.
- Search and Explore now support department/semester filters.
- Comment/reply delete actions are owner-only.
- Removed demo seeding command; replaced with academic-options setup and a guarded cleanup command.
- Gmail SMTP OTP uses environment-based settings. Configure a Google App Password.

## Setup
1. Create and activate a virtual environment, then install `requirements.txt`.
2. Copy `.env.example` to `.env`; set `SECRET_KEY`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM` using your Gmail and Google App Password. Never commit `.env`.
3. Run `flask --app run.py db upgrade` (if migrations are initialized).
4. Run `flask --app run.py init-academic-options` to add the supported departments and semesters. This command creates no courses or demo users.
5. Add courses using confirmed course information: `flask --app run.py add-course --department "Computer Science and Engineering" --code CSE3110 --title "Compiler Design" --semester 3-1`.
6. Run the app with `flask --app run.py run`.

## Remove existing demo/placeholder records
Back up the database first. Run `flask --app run.py clean-demo-data --confirm`. The cleanup command removes the demo account, demo/sample question and placeholder catalogue courses (CAT-*, GENERAL, CSE0000), including questions attached to those placeholders. This intentionally removes content attached to placeholder courses.

## Course-code rule
A code is uppercase-normalized and must be the selected department prefix followed by the semester digits and exactly two sequence digits. Example: `CSE3110` for semester `3-1`; `ME1101` for `1-1`. A course must be linked to its semester before it can be used in questions.

## Verification
Automated tests were not run in this environment because Flask dependencies could not be installed (network/package index unavailable). Python syntax compilation was performed for the app modules.
