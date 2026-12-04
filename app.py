
"""Meridian Expenses — remediated teaching application.

This copy addresses the seven findings selected for the CA1 assessment,
plus weak password hashing and unsafe development defaults. Keep it bound
to localhost during coursework testing.
"""

import csv
import io
import json
import os
import re
import sqlite3
from decimal import Decimal, InvalidOperation
from functools import wraps
from io import BytesIO
from pathlib import Path

from flask import (
    Flask, abort, g, redirect, render_template, request, send_file,
    session, url_for,
)
from werkzeug.security import check_password_hash

ROOT_DIR = Path(__file__).resolve().parent
DB = os.environ.get("DB_PATH", str(ROOT_DIR / "expenses.db"))
RECEIPTS_DIR = ROOT_DIR / "receipts"

app = Flask(__name__)

# Never ship a known or source-controlled signing key. Set this environment
# variable separately for each deployment. Rotating it invalidates old cookies.
secret_key = os.environ.get("FLASK_SECRET_KEY")
if not secret_key:
    raise RuntimeError(
        "FLASK_SECRET_KEY is not set. Generate a random secret and set it "
        "in your environment before starting the application."
    )

app.secret_key = secret_key
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    # Local coursework runs over HTTP. Set FLASK_ENV=production behind HTTPS
    # to enable Secure cookies in a real deployment.
    SESSION_COOKIE_SECURE=os.environ.get("FLASK_ENV") == "production",
)


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close(_exc):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "uid" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def privileged_user():
    return session.get("role") == "finance"


def authorised_for_claim(claim_row):
    return claim_row["user_id"] == session.get("uid") or privileged_user()


@app.route("/", methods=["GET"])
@login_required
def index():
    # Parameterise all values, including values obtained from the session.
    rows = db().execute(
        "SELECT * FROM claims WHERE user_id = ? ORDER BY id DESC",
        (session["uid"],),
    ).fetchall()
    return render_template("index.html", claims=rows, user=session.get("name"))


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        # Fetch by a parameterised username, then verify a salted password hash.
        row = db().execute(
            "SELECT id, name, role, password FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if row and check_password_hash(row["password"], password):
            session.clear()
            session["uid"] = row["id"]
            session["name"] = row["name"]
            session["role"] = row["role"]
            return redirect(url_for("index"))
        error = "Invalid username or password."
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/claim/<int:cid>")
@login_required
def claim(cid):
    row = db().execute(
        "SELECT * FROM claims WHERE id = ?", (cid,)
    ).fetchone()
    if row is None:
        abort(404)
    if not authorised_for_claim(row):
        abort(403)
    return render_template("claim.html", c=row)

@app.route("/claim/<int:cid>/approve", methods=["POST"])
@login_required
def approve_claim(cid):
    # Deliberate Flaw 6 test: missing role and ownership checks.
    db().execute(
        "UPDATE claims SET status = 'approved' WHERE id = ?",
        (cid,),
    )
    db().commit()
    return redirect(url_for("claim", cid=cid))


@app.route("/claim/new", methods=["POST"])
@login_required
def new_claim():
    merchant = request.form.get("merchant", "").strip()
    note = request.form.get("note", "")

    # BR-01: Accept standard decimal notation only,
    # with a maximum of two decimal places.
    amount_raw = request.form.get("amount", "")

    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", amount_raw):
        abort(
            400,
            description=(
                "Amount must use standard decimal notation "
                "with up to two decimal places."
            ),
        )

    try:
        amount = Decimal(amount_raw)
    except InvalidOperation:
        abort(400, description="Amount must be a valid number.")

    if not amount.is_finite() or amount <= 0:
        abort(400, description="Amount must be greater than zero.")

    # BR-02 and BR-03: Validate merchant and note.
    if not merchant or len(merchant) > 120 or len(note) > 2000:
        abort(400, description="Invalid merchant or note length.")

    db().execute(
        "INSERT INTO claims (user_id, merchant, amount, note, status) "
        "VALUES (?, ?, ?, ?, 'pending')",
        (session["uid"], merchant, str(amount), note),
    )
    db().commit()
    return redirect(url_for("index"))


@app.route("/receipt")
@login_required
def receipt():
    # Accept only the expected receipt naming convention, never an arbitrary path.
    supplied_name = request.args.get("f", "")
    match = re.fullmatch(r"claim-([1-9][0-9]*)\.txt", supplied_name)
    if not match:
        abort(404)

    claim_id = int(match.group(1))
    claim_row = db().execute(
        "SELECT id, user_id FROM claims WHERE id = ?", (claim_id,)
    ).fetchone()
    if claim_row is None:
        abort(404)
    if not authorised_for_claim(claim_row):
        abort(403)

    receipts_root = RECEIPTS_DIR.resolve()
    receipt_path = (RECEIPTS_DIR / f"claim-{claim_id}.txt").resolve()
    try:
        receipt_path.relative_to(receipts_root)
    except ValueError:
        abort(404)
    if not receipt_path.is_file():
        abort(404)

    return send_file(receipt_path, as_attachment=True)


@app.route("/export")
@login_required
def export():
    if not privileged_user():
        abort(403)

    month = request.args.get("month", "2026-09")
    if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month):
        abort(400, description="Month must use YYYY-MM format.")

    # Do not invoke a shell. Build the CSV directly from parameter-free SQL.
    rows = db().execute(
        "SELECT id, user_id, merchant, amount, note, status "
        "FROM claims ORDER BY id"
    ).fetchall()
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["id", "user_id", "merchant", "amount", "note", "status"])
    for row in rows:
        writer.writerow([row[key] for key in (
            "id", "user_id", "merchant", "amount", "note", "status"
        )])

    stream = BytesIO(output.getvalue().encode("utf-8"))
    return send_file(
        stream,
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"expenses-{month}.csv",
    )


@app.route("/prefs", methods=["POST"])
@login_required
def prefs():
    # JSON is data-only; never use pickle or another executable deserialiser.
    raw_preferences = request.form.get("prefs", "")
    try:
        preferences = json.loads(raw_preferences)
    except (TypeError, json.JSONDecodeError):
        abort(400, description="Preferences must be valid JSON.")

    if not isinstance(preferences, dict):
        abort(400, description="Preferences must be a JSON object.")

    allowed = {"theme", "currency", "notifications"}
    if set(preferences) - allowed:
        abort(400, description="Unsupported preference.")
    if "theme" in preferences and (
        not isinstance(preferences["theme"], str)
        or preferences["theme"] not in {"light", "dark"}
    ):
        abort(400, description="Invalid theme.")
    if "currency" in preferences and (
        not isinstance(preferences["currency"], str)
        or preferences["currency"] not in {"EUR", "GBP", "USD"}
    ):
        abort(400, description="Invalid currency.")
    if "notifications" in preferences and not isinstance(preferences["notifications"], bool):
        abort(400, description="Notifications must be true or false.")

    session["prefs"] = preferences
    return redirect(url_for("index"))


@app.route("/admin/users")
@login_required
def admin_users():
    if session.get("role") != "admin":
        abort(403)
    rows = db().execute(
        "SELECT id, username, name, role FROM users ORDER BY id"
    ).fetchall()
    return render_template("admin.html", users=rows)


# The former /debug/config endpoint has been removed. Secrets and filesystem
# paths must never be returned by an application debugging route.


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
