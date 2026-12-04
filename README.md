# Meridian Expenses – Security Pipeline

This repository contains the remediated Meridian Expenses Flask application and an automated security pipeline developed as part of the MSc Cybersecurity coursework.

The project focuses on identifying application vulnerabilities, checking third-party dependencies, detecting exposed secrets and testing security controls before changes are merged.

## 1. Repository Overview

The repository includes:

- The remediated Flask expense-claim application.
- Automated security checks using GitHub Actions.
- Application-specific security and regression tests.
- Access-control and business-rule documentation.
- Security gate policy and supporting evidence.

The original vulnerable application is retained separately as the baseline for before-and-after comparisons. This repository is intended for local coursework testing, not production deployment.

## 2. Security Pipeline

The GitHub Actions workflow runs five checking jobs:

| Check | Purpose |
|---|---|
| Gitleaks | Detects exposed secrets and credentials. |
| Bandit | Identifies potential security issues in Python code. |
| Semgrep | Performs additional static code analysis. |
| pip-audit | Checks dependencies for known vulnerabilities. |
| Regression tests | Tests application security controls and business rules. |

The five jobs run in parallel and feed into a final **Security gate**. The gate passes only when all required checks succeed. It is configured as a required status check for pull requests targeting `main`.

The workflow also supports pushes to `main`, scheduled runs and manual execution.

## 3. Application Setup (Windows PowerShell)

Create a virtual environment and install the dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Generate a fresh Flask secret, initialise the database and start the application:

```powershell
$env:FLASK_SECRET_KEY = (& .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))").Trim()
.\.venv\Scripts\python.exe seed.py
.\.venv\Scripts\python.exe app.py
```

Open `http://127.0.0.1:5000`.

### Sample accounts

| Username | Password | Role |
|---|---|---|
| `jdoe` | `password1` | staff |
| `rsmith` | `letmein` | staff |
| `achen` | `Summer2026` | finance |
| `admin` | `admin` | admin |

These are coursework test credentials and should not be used outside the local environment. Keep the generated Flask secret private. The original teaching key was disclosed, so a new key is required.

The seed script creates `expenses.db` if it does not exist and refuses to overwrite an existing database by default. To deliberately reset it:

```powershell
$env:ALLOW_DEFAULT_DB_SEED = "1"
.\.venv\Scripts\python.exe seed.py
Remove-Item Env:\ALLOW_DEFAULT_DB_SEED
```

## 4. Security Remediation

The application includes the following changes:

- Parameterised SQL queries and Werkzeug password-hash verification.
- Authentication and ownership checks for claims and receipt downloads.
- Admin-only access to the user directory.
- Jinja HTML auto-escaping for claim notes.
- Receipt filename validation and path restrictions.
- CSV export without shell commands, with month validation.
- JSON preference handling with an allowlist instead of `pickle`.
- Removal of `/debug/config`.
- A generated Flask signing key, explicit session-cookie settings and disabled debug mode.
- Salted password hashing in the seed script.

## 5. Testing

Run the security regression checks:

```powershell
.\.venv\Scripts\python.exe security_regression_tests.py
```

Run the pytest suite:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

The pytest tests use an isolated temporary database. The security regression checks use the local Flask test client.

## 6. Known Limitation

Explicit CSRF-token validation has not been implemented for the state-changing `/claim/new` and `/prefs` routes. `SameSite=Lax` provides some protection but is not a replacement for CSRF tokens. This remains an additional observation outside the seven selected findings and the 20-check regression suite.

## 7. Documentation

Additional project documentation is available in the `docs/` directory:

- `access-policy.md` – access-control and business-rule requirements.
- `gate-policy.md` – security checks, gate conditions and merge requirements.