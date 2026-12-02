"""Create the local teaching database with fictitious sample data."""

import os
import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash

ROOT_DIR = Path(__file__).resolve().parent
DEFAULT_DB = (ROOT_DIR / "expenses.db").resolve()
DB = Path(os.environ.get("DB_PATH", str(DEFAULT_DB)))


def seed_database(db_path=DB):
    """Create sample data at db_path; guard the real default database."""
    db_path = Path(db_path).resolve()
    if (
    db_path == DEFAULT_DB
    and db_path.exists()
    and os.environ.get("ALLOW_DEFAULT_DB_SEED") != "1"
):
        raise RuntimeError(
            "Refusing to seed expenses.db. Set DB_PATH to an isolated path, "
            "or ALLOW_DEFAULT_DB_SEED=1 for a deliberate reset."
        )
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    connection = sqlite3.connect(db_path)
    connection.executescript("""
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT,
    password TEXT,
    name TEXT,
    role TEXT
);
CREATE TABLE claims (
    id INTEGER PRIMARY KEY,
    user_id INTEGER,
    merchant TEXT,
    amount REAL,
    note TEXT,
    status TEXT
);
""")
    users = [
        ("jdoe", "password1", "Jane Doe", "staff"),
        ("rsmith", "letmein", "Rob Smith", "staff"),
        ("achen", "Summer2026", "Ada Chen", "finance"),
        ("admin", "admin", "System Admin", "admin"),
    ]
    for username, password, name, role in users:
        connection.execute(
            "INSERT INTO users (username, password, name, role) VALUES (?, ?, ?, ?)",
            (username, generate_password_hash(password), name, role),
        )
    claims = [
        (1, "Dublin Coach", 24.50, "Client visit", "approved"),
        (1, "Aer Lingus", 310.00, "Conference travel", "pending"),
        (2, "Tesco", 18.20, "Team lunch", "approved"),
        (3, "Hotel Riu", 480.00, "Offsite accommodation", "pending"),
        (4, "Amazon", 129.99, "Spare laptop charger", "approved"),
    ]
    for user_id, merchant, amount, note, status in claims:
        connection.execute(
            "INSERT INTO claims (user_id, merchant, amount, note, status) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, merchant, amount, note, status),
        )
    connection.commit()
    connection.close()
    # Preserve the original local seed behavior without letting automated
    # tests overwrite the repository's receipt fixtures.
    if db_path == DEFAULT_DB:
        receipts = ROOT_DIR / "receipts"
        receipts.mkdir(exist_ok=True)
        for claim_id in range(1, 6):
            (receipts / f"claim-{claim_id}.txt").write_text(
                f"Meridian Expenses — receipt for claim {claim_id}\n"
                "Sample data. Not a real receipt.\n",
                encoding="utf-8",
            )
    return db_path


if __name__ == "__main__":
    print("Seeded:", seed_database())
