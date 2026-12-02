# HR Leave & Application Management Support
Independent HR leave and enterprise application support prototype (the earlier HR source was not available). Flask, SQLite, Jinja2, Flask-Login. Leave requests and manager approvals; incident/request tickets, assignment and resolution; priority-based SLA deadlines; RCA, change approval, regression test evidence, release tracking, knowledge articles, feedback and audit history. Ticket access restricted to the requester and authorized support/admin roles; management approval is separated from employee requests. This is a local synthetic demonstration, not a deployed support service.

## Windows local run
```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:AMS_PASSWORD_EMPLOYEE = 'replace-with-unique-password-1'
$env:AMS_PASSWORD_MANAGER = 'replace-with-unique-password-2'
$env:AMS_PASSWORD_SUPPORT = 'replace-with-unique-password-3'
$env:AMS_PASSWORD_ADMIN = 'replace-with-unique-password-4'
$env:AMS_SECRET_KEY = 'replace-with-a-long-random-secret'
.\.venv\Scripts\python.exe app.py
```
Open http://127.0.0.1:5000. Use configured role names as usernames. Passwords are hashed at initial account creation; changing env variables does not reset existing users. Use a new local database for a fresh demo. No public exposure; a real deployment requires proper WSGI hosting, TLS, rate limiting, individual accounts, account recovery, operational backups, privacy review and security testing.

## Demonstration
Employee requests leave; manager approves. Employee reports incident; support/admin assigns, starts and resolves with RCA. User can provide feedback. Support creates a linked change request; admin approves; support records failed or passed regression; only a passing test permits admin release with unique version and notes. Support creates a sanitized KB article. Admin reviews audit history. SLA priority P1/P2/P3 = 4/24/72 elapsed hours, with no holiday calendar. SLA breach is evaluated against UTC resolution time, not closure.

## Tests and evidence
Run `python -m pytest -q`. `docs/UAT.md` is a plan, not evidence of real users. The supplied CI workflow has not yet run. The pure Python domain tests run even when Flask is unavailable; CI explicitly imports Flask and Flask-Login so the web tests cannot silently skip due to missing dependencies. Do not enter real employee information in this demo or in public GitHub issues.
