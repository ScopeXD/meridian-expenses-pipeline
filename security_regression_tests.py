"""Local regression checks for the remediated Meridian Expenses app.
Run after installing requirements and running seed.py. The script uses Flask's
local test client; it does not start a network listener.
"""

import json
import os
import pickle
import re
import secrets
from pathlib import Path

os.environ.setdefault("FLASK_SECRET_KEY", secrets.token_hex(32))

from app import app, DB  # noqa: E402

app.testing = True
ROOT = Path(__file__).resolve().parent


def report(name, passed, detail=""):
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))
    return passed


results = []

# A fresh unauthenticated client must not access protected resources.
anon = app.test_client()
response = anon.get("/claim/3")
results.append(report("Anonymous claim access blocked", response.status_code == 302))
response = anon.get("/admin/users")
results.append(report("Anonymous admin access blocked", response.status_code == 302))
response = anon.get("/debug/config")
results.append(report("Debug configuration endpoint removed", response.status_code == 404))
response = anon.post("/prefs", data={"prefs": "{}"})
results.append(report("Preferences require authentication", response.status_code == 302))
response = anon.get("/export?month=2026-09")
results.append(report("Export requires authentication", response.status_code == 302))

# Login SQL injection must not authenticate.
sqli = app.test_client()
response = sqli.post("/login", data={
    "username": "' OR 1=1 -- ",
    "password": "wrong-password",
})
with sqli.session_transaction() as flask_session:
    no_sqli_login = "uid" not in flask_session
results.append(report("Login SQL injection blocked", no_sqli_login and response.status_code == 200))

# Jane can see her own claims but not Rob's claim or the admin directory.
jane = app.test_client()
login_response = jane.post("/login", data={"username": "jdoe", "password": "password1"})
with jane.session_transaction() as flask_session:
    jane_logged_in = flask_session.get("uid") == 1 and flask_session.get("role") == "staff"
results.append(report("Jane login works", login_response.status_code == 302 and jane_logged_in))

home = jane.get("/")
claim_ids = re.findall(r'href="/claim/(\d+)"', home.get_data(as_text=True))
claim_ids = set(claim_ids)

with app.app_context():
    import sqlite3
    with sqlite3.connect(DB) as connection:
        expected_ids = {
            str(row[0])
            for row in connection.execute(
                "SELECT id FROM claims WHERE user_id = 1"
            ).fetchall()
        }

results.append(report(
    "Jane sees only her own claim list",
    claim_ids == expected_ids
))

response = jane.get("/claim/3")
results.append(report("Cross-user claim access blocked", response.status_code == 403))
response = jane.get("/admin/users")
results.append(report("Staff admin-directory access blocked", response.status_code == 403))

# XSS must be rendered as escaped text, not an executable script element.
xss_payload = "<script>alert('Stored XSS')</script>"
response = jane.post("/claim/new", data={
    "merchant": "Regression XSS",
    "amount": "1",
    "note": xss_payload,
})
new_id = None
if response.status_code == 302:
    with app.app_context():
        import sqlite3
        connection = sqlite3.connect(DB)
        row = connection.execute(
            "SELECT id FROM claims WHERE user_id = 1 AND merchant = ? ORDER BY id DESC LIMIT 1",
            ("Regression XSS",),
        ).fetchone()
        connection.close()
        if row:
            new_id = row[0]
if new_id is not None:
    body = jane.get(f"/claim/{new_id}").get_data(as_text=True)
    xss_blocked = "<script>alert('Stored XSS')</script>" not in body and "&lt;script&gt;" in body
else:
    xss_blocked = False
results.append(report("Stored XSS output is escaped", xss_blocked))

# Receipt traversal is rejected; a legitimate owner receipt remains available.
response = jane.get("/receipt?f=../app.py")
results.append(report("Receipt path traversal blocked", response.status_code == 404))
response = jane.get("/receipt?f=claim-1.txt")
results.append(report("Owner can download own receipt", response.status_code == 200))

# Export must validate the month and never execute shell metacharacters.
finance = app.test_client()
finance.post("/login", data={"username": "achen", "password": "Summer2026"})
command_marker = ROOT / "regression_command_marker.txt"
if command_marker.exists():
    command_marker.unlink()
malicious_month = "x&echo REGRESSION_MARKER>regression_command_marker.txt&rem"
response = finance.get("/export", query_string={"month": malicious_month})
command_blocked = response.status_code == 400 and not command_marker.exists()
results.append(report("Export command injection blocked", command_blocked))
response = finance.get("/export?month=2026-09")
results.append(report("Valid finance CSV export works", response.status_code == 200 and response.mimetype == "text/csv"))

# The former pickle payload is rejected as non-JSON. Its reduce hook must not run.
pickle_marker = ROOT / "regression_pickle_marker.txt"
if pickle_marker.exists():
    pickle_marker.unlink()
class HarmlessMarker:
    def __reduce__(self):
        return (os.system, (f'echo PICKLE_SHOULD_NOT_RUN>{pickle_marker.name}',))

pickle_hex = pickle.dumps(HarmlessMarker()).hex()
response = jane.post("/prefs", data={"prefs": pickle_hex})
pickle_blocked = response.status_code == 400 and not pickle_marker.exists()
results.append(report("Unsafe pickle payload rejected", pickle_blocked))
response = jane.post("/prefs", data={"prefs": json.dumps({"theme": "dark", "currency": "EUR"})})
results.append(report("Valid JSON preferences accepted", response.status_code == 302))

# Only an admin may view the user directory.
admin = app.test_client()
admin.post("/login", data={"username": "admin", "password": "admin"})
response = admin.get("/admin/users")
results.append(report("Admin role can access user directory", response.status_code == 200))

# Confirm the app uses the externally supplied key and secure cookie defaults.
results.append(report("Secret key comes from environment", app.secret_key == os.environ["FLASK_SECRET_KEY"]))
results.append(report("Session cookie HttpOnly enabled", app.config.get("SESSION_COOKIE_HTTPONLY") is True))

# Clean up markers if a regression test unexpectedly created them.
for marker in (command_marker, pickle_marker):
    if marker.exists():
        marker.unlink()

print("\nRegression summary: %d/%d passed" % (sum(results), len(results)))
if not all(results):
    raise SystemExit(1)
