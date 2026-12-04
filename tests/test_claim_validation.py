
import os
import sqlite3

import pytest


def login(client, username="jdoe", password="password1"):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=True,
    )


def get_claim(merchant):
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
    data = {
        "merchant": merchant,
        "amount": "25.50",
        "note": "Validation test",
    }
    data.update(extra)

    return client.post("/claim/new", data=data)


# BR-01: Amount must be a positive standard decimal
# with no more than two decimal places.

@pytest.mark.parametrize(
    "amount",
    ["1", "1.0", "1.00", "5.50", "1000"],
)
def test_valid_claim_amounts_are_accepted(client, amount):
    login(client)

    response = submit_claim(client, amount=amount)

    assert response.status_code == 302
    assert get_claim("Validation Test Merchant") is not None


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
    ],
)
def test_invalid_claim_amounts_are_rejected(client, amount):
    login(client)

    response = submit_claim(client, amount=amount)

    assert response.status_code == 400
    assert get_claim("Validation Test Merchant") is None


# BR-02: Merchant is required and cannot exceed 120 characters.

@pytest.mark.parametrize(
    "merchant",
    [
        "",
        "   ",
        "M" * 121,
    ],
)
def test_invalid_merchants_are_rejected(client, merchant):
    login(client)

    response = submit_claim(client, merchant=merchant)

    assert response.status_code == 400
    assert get_claim(merchant) is None


def test_valid_merchant_is_accepted(client):
    login(client)

    response = submit_claim(client, merchant="Valid Merchant")

    assert response.status_code == 302
    assert get_claim("Valid Merchant") is not None


# BR-03: Note is optional and cannot exceed 2,000 characters.

def test_claim_without_note_is_accepted(client):
    login(client)

    response = submit_claim(client, note="")

    assert response.status_code == 302


def test_note_at_2000_characters_is_accepted(client):
    login(client)

    response = submit_claim(client, note="N" * 2000)

    assert response.status_code == 302


def test_note_over_2000_characters_is_rejected(client):
    login(client)

    response = submit_claim(client, note="N" * 2001)

    assert response.status_code == 400
    assert get_claim("Validation Test Merchant") is None


# BR-04: Claim ownership must come from the authenticated user.

def test_claim_owner_cannot_be_manipulated(client):
    login(client, "jdoe", "password1")

    response = submit_claim(
        client,
        user_id="2",
    )

    assert response.status_code == 302

    claim = get_claim("Validation Test Merchant")

    assert claim is not None
    assert claim[0] == 1


# BR-05: New claims must always have pending status.

def test_new_claim_status_is_pending(client):
    login(client)

    response = submit_claim(client)

    assert response.status_code == 302

    claim = get_claim("Validation Test Merchant")

    assert claim is not None
    assert claim[3] == "pending"


def test_user_cannot_set_approved_status(client):
    login(client)

    response = submit_claim(
        client,
        status="approved",
    )

    assert response.status_code == 302

    claim = get_claim("Validation Test Merchant")

    assert claim is not None
    assert claim[3] == "pending"
