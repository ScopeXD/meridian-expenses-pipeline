# Remediation notes — seven locked findings

Use the original `sps-ca1-flask-expenses.zip` as the vulnerable “before” baseline and this project as the corrected “after” implementation. The excerpts below identify the central change for each finding; consult `app.py` and `templates/claim.html` for the complete implementations.

## 1. Unsafe deserialization — CWE-502 (`POST /prefs`)

**Before**

```python
blob = request.form.get("prefs", "")
data = pickle.loads(bytes.fromhex(blob))
session["prefs"] = data
```

**After**

```python
raw_preferences = request.form.get("prefs", "")
try:
    preferences = json.loads(raw_preferences)
except (TypeError, json.JSONDecodeError):
    abort(400)

if not isinstance(preferences, dict):
    abort(400)
# Validate an explicit allowlist of keys and value types before storing.
session["prefs"] = preferences
```

The remediated route also requires authentication. JSON parsing treats input as data; it does not reconstruct arbitrary Python objects or invoke pickle reduction callables. The application accepts only an allowlisted preferences object.

## 2. OS command injection — CWE-78 (`GET /export`)

**Before**

```python
subprocess.call(command_string, shell=True)
```

**After**

```python
if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month):
    abort(400)

rows = db().execute(
    "SELECT id, user_id, merchant, amount, note, status "
    "FROM claims ORDER BY id"
).fetchall()
writer = csv.writer(output)
```

The corrected route generates the CSV in Python and never invokes a shell. Month input is constrained to a `YYYY-MM` value. Access is also limited to authenticated finance/admin users.

## 3. SQL injection — CWE-89 (`POST /login`)

**Before**

```python
q = ("SELECT id, name, role FROM users "
     "WHERE username = '%s' AND password = '%s'" % (u, hash_pw(p)))
row = db().execute(q).fetchone()
```

**After**

```python
row = db().execute(
    "SELECT id, name, role, password FROM users WHERE username = ?",
    (username,),
).fetchone()
if row and check_password_hash(row["password"], password):
    ...
```

The username is bound as a SQL parameter. Password verification is performed by Werkzeug's password-hash verifier rather than by interpolating a password hash into the SQL statement. The index route's session-derived `uid` query is parameterised as well, so no remaining route relies on SQL string interpolation for that value.

## 4. Path traversal — CWE-22 (`GET /receipt`)

**Before**

```python
name = request.args.get("f", "")
return send_file(os.path.join("receipts", name))
```

**After**

```python
match = re.fullmatch(r"claim-([1-9][0-9]*)\.txt", supplied_name)
if not match:
    abort(404)
# Confirm claim ownership, then resolve a server-generated filename.
receipt_path = (RECEIPTS_DIR / f"claim-{claim_id}.txt").resolve()
receipt_path.relative_to(RECEIPTS_DIR.resolve())
return send_file(receipt_path, as_attachment=True)
```

The route no longer accepts an arbitrary filesystem path. It accepts only the expected receipt-name pattern, confirms that the current user may access the corresponding claim, resolves the path, and verifies that it remains below the receipts directory. `relative_to` raises `ValueError` if the resolved file is outside the allowed directory; the route converts that to a not-found response.

## 5. Stored XSS — CWE-79 (`templates/claim.html`)

**Before**

```html
{{ c['note']|safe }}
```

**After**

```html
{{ c['note'] }}
```

Jinja auto-escapes values in HTML templates by default. Removing `safe` restores contextual HTML escaping, so submitted markup is rendered as text rather than executable script. Input filtering alone is not a substitute for output encoding.

## 6. Broken access control — CWE-862 (`/claim`, `/admin/users`, and related routes)

**Before**

```python
row = db().execute(
    "SELECT * FROM claims WHERE id = ?", (cid,)
).fetchone()
# No authentication or ownership/role check.
```

**After**

```python
@login_required
def claim(cid):
    row = db().execute(
        "SELECT * FROM claims WHERE id = ?", (cid,)
    ).fetchone()
    if row is None:
        abort(404)
    if not authorised_for_claim(row):
        abort(403)
```

The admin directory separately checks `session['role'] == 'admin'`. This is one consolidated finding with several demonstrated access-control failures: anonymous claim access, horizontal access to another employee's claim, anonymous admin-directory access, and vertical access by a staff user. The new-claim, preferences, receipt, export, and index routes also have appropriate authentication/role checks.

## 7. Sensitive information disclosure and related hardcoded key — CWE-215 (with CWE-321 weakness)

**Before**

```python
app.secret_key = "meridian-dev-key"

@app.route("/debug/config")
def debug_config():
    return {"secret_key": app.secret_key, "db": DB, ...}
```

**After**

```python
secret_key = os.environ.get("FLASK_SECRET_KEY")
if not secret_key:
    raise RuntimeError("FLASK_SECRET_KEY is not set")
app.secret_key = secret_key
```

The `/debug/config` endpoint is removed. The static source-code key is replaced with a deployment-provided random key; the previously disclosed key must be rotated so old signed sessions are invalidated. This addresses both direct debug-information disclosure (CWE-215, a specific form of CWE-200) and the related hardcoded cryptographic key weakness (CWE-321). The path-traversal fix separately prevents reading the source file through `/receipt`.

## Additional hardening applied

- The seed script stores salted Werkzeug password hashes instead of MD5 hashes (addresses the supplementary weak-password-hashing observation).
- Flask debug mode is disabled.
- Session cookies explicitly set `HttpOnly` and `SameSite=Lax`. `Secure` is enabled when `FLASK_ENV=production`; local coursework runs use HTTP on loopback.
- New claims use the authenticated session's user ID, validate the amount, and limit input lengths.

## Additional observation — CSRF (outside the seven-finding scope)

The POST routes do not implement explicit CSRF-token validation. In particular, the state-changing `/claim/new` and `/prefs` endpoints should be protected with a CSRF mechanism (for example, synchronizer tokens or a well-configured CSRF extension) in a production deployment. The application sets session cookies to `SameSite=Lax`, which provides some browser-level mitigation, but this is not a substitute for explicit CSRF protection. CSRF was recorded as an additional observation and was not one of the seven selected findings or a check in the 20-test regression suite.

## Regression verification

Run `security_regression_tests.py` after installing dependencies, setting `FLASK_SECRET_KEY`, and running `seed.py`. The script checks that the selected exploit paths are blocked and that normal owner/admin/finance workflows still operate. Capture your own terminal output and screenshots from your machine for the assessment; do not state that a test passed until you have run it and observed the result.
