
import os
import sqlite3
from decimal import Decimal

import pytest


def login(client, username="jdoe", password="password1"):
    """Log in and verify that the test client is authenticated."""
    response = client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=True,
    )

    assert response.status_code == 200

    with client.session_transaction() as session:
        assert session.get("uid") is not None


def claim_count():
    """Return the number of claims currently stored in the test database."""
    connection = sqlite3.connect(os.environ["DB_PATH"])
    try:
        return connection.execute(
            "SELECT COUNT(*) FROM claims"
        ).fetchone()[0]
    finally:
        connection.close()


def get_claim(merchant):
    """Retrieve a claim's stored owner, amount, note and status."""
    connection = sqlite3.connect(os.environ["DB_PATH"])
    try:
        return connection.execute(
            "SELECT user_id, amount, note, status "
            "FROM claims WHERE merchant = ?",
            (merchant,),
        ).fetchone()
    finally:
        connection.close()


def submit_claim(client, merchant="Validation Test Merchant", **extra):
    """Submit a claim using the supplied form values."""
    data = {
        "merchant": merchant,
        "amount": "25.50",
        "note": "Validation test",
    }
    data.update(extra)

    return client.post("/claim/new", data=data)


# BR-01: Amount must be positive standard decimal notation
# with no more than two decimal places.

@pytest.mark.parametrize(
    "amount",
    ["1", "1.0", "1.00", "5.50", "1000"],
    ids=[
        "integer",
        "one-decimal-place",
        "two-decimal-places",
        "decimal-value",
        "large-integer",
    ],
)
def test_valid_claim_amounts_are_accepted(client, amount):
    """BR-01: Accept valid positive monetary amounts."""
    login(client)
    before = claim_count()

    response = submit_claim(client, amount=amount)

    assert response.status_code == 302
    assert claim_count() == before + 1

    stored = get_claim("Validation Test Merchant")
    assert stored is not None
    assert Decimal(stored[1]) == Decimal(amount)
    assert stored[0] == 1
    assert stored[3] == "pending"


@pytest.mark.parametrize(
    "amount",
    [
        "0",
        "-5",
        "+5",
        "1e3",
        "0.001",
        " 5 ",
        "1_000",
        "NaN",
        "Infinity",
        "abc",
        "",
        "٥",
    ],
    ids=[
        "zero",
        "negative",
        "leading-plus",
        "scientific-notation",
        "three-decimal-places",
        "surrounding-whitespace",
        "underscore",
        "nan",
        "infinity",
        "non-numeric",
        "empty",
        "arabic-indic-digit",
    ],
)
def test_invalid_claim_amounts_are_rejected(client, amount):
    """BR-01: Reject zero, negative, malformed and non-standard amount formats."""
    login(client)
    before = claim_count()

    response = submit_claim(client, amount=amount)

    assert response.status_code == 400
    assert claim_count() == before


# BR-02: Merchant is required and cannot exceed 120 characters.

@pytest.mark.parametrize(
    "merchant",
    ["", "   ", "M" * 121],
    ids=["empty", "whitespace-only", "over-120-characters"],
)
def test_invalid_merchants_are_rejected(client, merchant):
    """BR-02: Reject missing, blank or over-length merchant names."""
    login(client)
    before = claim_count()

    response = submit_claim(client, merchant=merchant)

    assert response.status_code == 400
    assert claim_count() == before


def test_valid_merchant_is_accepted(client):
    """BR-02: Store a valid merchant name."""
    login(client)
    before = claim_count()

    response = submit_claim(client, merchant="Valid Merchant")

    assert response.status_code == 302
    assert claim_count() == before + 1

    stored = get_claim("Valid Merchant")
    assert stored is not None


# BR-03: Note is optional and cannot exceed 2,000 characters.

def test_claim_without_note_is_accepted(client):
    """BR-03: Allow an optional empty note."""
    login(client)
    before = claim_count()

    response = submit_claim(client, note="")

    assert response.status_code == 302
    assert claim_count() == before + 1

    stored = get_claim("Validation Test Merchant")
    assert stored is not None
    assert stored[2] == ""


def test_note_at_2000_characters_is_accepted(client):
    """BR-03: Accept and store a note of exactly 2,000 characters."""
    login(client)
    note = "N" * 2000
    before = claim_count()

    response = submit_claim(client, note=note)

    assert response.status_code == 302
    assert claim_count() == before + 1

    stored = get_claim("Validation Test Merchant")
    assert stored is not None
    assert len(stored[2]) == 2000


def test_note_over_2000_characters_is_rejected(client):
    """BR-03: Reject a note longer than 2,000 characters."""
    login(client)
    before = claim_count()

    response = submit_claim(client, note="N" * 2001)

    assert response.status_code == 400
    assert claim_count() == before


# BR-04: Claim ownership must come from the authenticated user.

def test_claim_owner_cannot_be_manipulated(client):
    """BR-04: Ignore a submitted owner ID and use the authenticated user's ID."""
    login(client, "jdoe", "password1")
    before = claim_count()

    response = submit_claim(client, user_id="2")

    assert response.status_code == 302
    assert claim_count() == before + 1

    stored = get_claim("Validation Test Merchant")
    assert stored is not None
    assert stored[0] == 1


# BR-05: New claims must always have pending status.

def test_new_claim_status_is_pending(client):
    """BR-05: Store every new claim with pending status."""
    login(client)
    before = claim_count()

    response = submit_claim(client)

    assert response.status_code == 302
    assert claim_count() == before + 1

    stored = get_claim("Validation Test Merchant")
    assert stored is not None
    assert stored[3] == "pending"


def test_user_cannot_set_approved_status(client):
    """BR-05: Ignore a submitted approval status when creating a claim."""
    login(client)
    before = claim_count()

    response = submit_claim(client, status="approved")

    assert response.status_code == 302
    assert claim_count() == before + 1

    stored = get_claim("Validation Test Merchant")
    assert stored is not None
    assert stored[3] == "pending"
