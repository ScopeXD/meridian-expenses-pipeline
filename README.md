# Meridian Expenses — remediated coursework copy

This is a separate, corrected copy of the deliberately vulnerable Meridian Expenses teaching application. Keep the original ZIP unchanged as the vulnerable baseline for your before/after comparisons. This application is for localhost coursework testing only.

## Setup (Windows PowerShell)

From this folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Generate a fresh secret for this local run and start the app:

```powershell
$env:FLASK_SECRET_KEY = (& .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))").Trim()
.\.venv\Scripts\python.exe seed.py
.\.venv\Scripts\python.exe app.py
```

Keep the secret private. For repeatable sessions, store a generated secret in a protected environment-variable store rather than in source code. The secret must be rotated because the original teaching key was disclosed. Starting with a new key invalidates cookies signed with the old key.

Open `http://127.0.0.1:5000`. Sample accounts remain the same:

| Username | Password | Role |
|---|---|---|
| `jdoe` | `password1` | staff |
| `rsmith` | `letmein` | staff |
| `achen` | `Summer2026` | finance |
| `admin` | `admin` | admin |

The seed script now stores salted password hashes. It recreates the sample database, so run it only when you intend to reset the local sample data.

## Security changes

- SQL statements use placeholders for user/session values; passwords are checked using Werkzeug's password-hash verifier.
- Claim viewing and receipt downloads require authentication and enforce ownership (finance/admin may access claims for their duties).
- The admin user directory is restricted to the `admin` role.
- Claim notes use Jinja's normal HTML auto-escaping; no `safe` filter is used.
- Receipt filenames are constrained to the expected `claim-N.txt` format, resolved under the receipts directory, and checked against the claim owner.
- Expense CSV export is generated with Python's `csv` and `sqlite3` modules; no shell is invoked. The month label is validated.
- Preferences use JSON with a strict allowlist, not `pickle`; the route also requires authentication.
- `/debug/config` has been removed.
- The Flask signing key is read from `FLASK_SECRET_KEY`; there is no source-code default. HttpOnly and SameSite session-cookie settings are explicit. Debug mode is disabled.
- The seed script uses Werkzeug salted password hashes instead of MD5.

## Additional observation outside the seven selected findings

The POST routes do not currently use explicit CSRF-token validation. The state-changing `/claim/new` and `/prefs` routes should receive CSRF protection before production deployment. `SameSite=Lax` is enabled for the session cookie, but it is defence in depth rather than a replacement for a CSRF token. CSRF is documented as an additional observation; it is not included in the seven-finding scope or the 20-check regression suite.

## Regression checks

After setup and seeding, set `FLASK_SECRET_KEY` in the PowerShell session and run:

```powershell
.\.venv\Scripts\python.exe security_regression_tests.py
```

The tests exercise the selected vulnerability cases and related hardening. They use only the local Flask test client. They may create temporary marker files in this project folder and remove them after checking.

## Assessment note

Use the original vulnerable source as the “before” implementation and this folder as the “after” implementation. Keep your own screenshots, terminal outputs, exploit scripts and AI Fluency declaration with your submission. Describe only results you personally rerun and observe.

Remember to include the CCT assessment cover page, Harvard references, and the compulsory AI Fluency declaration in your submission.
