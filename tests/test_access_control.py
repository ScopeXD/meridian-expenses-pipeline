
import pytest


def login(client, username, password):
    """Log in and verify that the test client is authenticated."""
    response = client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=True,
    )
    assert response.status_code == 200

    with client.session_transaction() as session:
        assert session.get("uid") is not None

    return response


# AC-01: Users can see their own claims only.

@pytest.mark.parametrize(
    "username,password,own_claim,other_claim",
    [
        ("jdoe", "password1", "Dublin Coach", "Tesco"),
        ("achen", "Summer2026", "Hotel Riu", "Dublin Coach"),
        ("admin", "admin", "Amazon", "Dublin Coach"),
    ],
    ids=[
        "staff-sees-own-only",
        "finance-sees-own-only",
        "admin-sees-own-only",
    ],
)
def test_users_see_only_their_own_claims(
    client, username, password, own_claim, other_claim
):
    """AC-01: Each role sees only claims belonging to the signed-in user."""
    login(client, username, password)

    response = client.get("/")

    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert own_claim in page
    assert other_claim not in page


# AC-02: Users can view their own claims.

@pytest.mark.parametrize(
    "username,password,claim_id,merchant",
    [
        ("jdoe", "password1", 1, "Dublin Coach"),
        ("achen", "Summer2026", 4, "Hotel Riu"),
        ("admin", "admin", 5, "Amazon"),
    ],
    ids=[
        "staff-own-claim",
        "finance-own-claim",
        "admin-own-claim",
    ],
)
def test_users_can_view_their_own_claim(
    client, username, password, claim_id, merchant
):
    """AC-02: Staff, Finance and Admin can view their own claim details."""
    login(client, username, password)

    response = client.get(f"/claim/{claim_id}")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert merchant in body


# AC-03: Only Finance can view another user's claim.

@pytest.mark.parametrize(
    "username,password,claim_id,expected_status,merchant",
    [
        ("jdoe", "password1", 3, 403, "Tesco"),
        ("achen", "Summer2026", 1, 200, "Dublin Coach"),
        ("admin", "admin", 1, 403, "Dublin Coach"),
    ],
    ids=[
        "staff-denied",
        "finance-allowed",
        "admin-denied",
    ],
)
def test_access_to_another_users_claim(
    client, username, password, claim_id, expected_status, merchant
):
    """AC-03: Only Finance can view another user's claim."""
    login(client, username, password)

    response = client.get(f"/claim/{claim_id}")
    body = response.get_data(as_text=True)

    assert response.status_code == expected_status

    if expected_status == 403:
        assert merchant not in body
    else:
        assert merchant in body


# AC-04: Users can download their own receipts.

@pytest.mark.parametrize(
    "username,password,claim_id",
    [
        ("jdoe", "password1", 1),
        ("achen", "Summer2026", 4),
        ("admin", "admin", 5),
    ],
    ids=[
        "staff-own-receipt",
        "finance-own-receipt",
        "admin-own-receipt",
    ],
)
def test_users_can_download_their_own_receipts(
    client, username, password, claim_id
):
    """AC-04: Each authenticated role can download its own receipt."""
    login(client, username, password)

    response = client.get(f"/receipt?f=claim-{claim_id}.txt")

    assert response.status_code == 200
    assert response.data


# AC-05: Only Finance can download another user's receipt.

@pytest.mark.parametrize(
    "username,password,claim_id,expected_status",
    [
        ("jdoe", "password1", 3, 403),
        ("achen", "Summer2026", 1, 200),
        ("admin", "admin", 1, 403),
    ],
    ids=[
        "staff-denied",
        "finance-allowed",
        "admin-denied",
    ],
)
def test_access_to_another_users_receipt(
    client, username, password, claim_id, expected_status
):
    """AC-05: Only Finance can download another user's receipt."""
    login(client, username, password)

    response = client.get(f"/receipt?f=claim-{claim_id}.txt")

    assert response.status_code == expected_status

    if expected_status == 403:
        body = response.get_data(as_text=True)
        assert f"claim-{claim_id}.txt" not in body
    else:
        assert response.data


# AC-06: All authenticated roles can create claims.

@pytest.mark.parametrize(
    "username,password",
    [
        ("jdoe", "password1"),
        ("achen", "Summer2026"),
        ("admin", "admin"),
    ],
    ids=["staff", "finance", "admin"],
)
def test_authenticated_users_can_create_claims(client, username, password):
    """AC-06: All authenticated roles can create their own claims."""
    login(client, username, password)

    response = client.post(
        "/claim/new",
        data={
            "merchant": "Test Merchant",
            "amount": "25.50",
            "note": "Access control test",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert "Test Merchant" in response.get_data(as_text=True)


# AC-07: Only Finance can export claims.

@pytest.mark.parametrize(
    "username,password,expected_status",
    [
        ("jdoe", "password1", 403),
        ("achen", "Summer2026", 200),
        ("admin", "admin", 403),
    ],
    ids=[
        "staff-denied",
        "finance-allowed",
        "admin-denied",
    ],
)
def test_csv_export_permissions(
    client, username, password, expected_status
):
    """AC-07: Only Finance can export claims as CSV."""
    login(client, username, password)

    response = client.get("/export")
    body = response.get_data(as_text=True)

    assert response.status_code == expected_status

    if expected_status == 403:
        assert "Dublin Coach" not in body
        assert "Tesco" not in body
        assert "Hotel Riu" not in body
    else:
        assert response.mimetype == "text/csv"
        assert "Dublin Coach" in body


# AC-08: All authenticated roles can save their own preferences.

@pytest.mark.parametrize(
    "username,password",
    [
        ("jdoe", "password1"),
        ("achen", "Summer2026"),
        ("admin", "admin"),
    ],
    ids=["staff", "finance", "admin"],
)
def test_authenticated_users_can_save_preferences(
    client, username, password
):
    """AC-08: Each authenticated user can save their own preferences."""
    login(client, username, password)

    response = client.post(
        "/prefs",
        data={"prefs": '{"theme":"dark"}'},
    )

    assert response.status_code == 302

    with client.session_transaction() as session:
        assert session["prefs"]["theme"] == "dark"


# AC-09: Only Admin can view the user directory.

@pytest.mark.parametrize(
    "username,password,expected_status",
    [
        ("jdoe", "password1", 403),
        ("achen", "Summer2026", 403),
        ("admin", "admin", 200),
    ],
    ids=[
        "staff-denied",
        "finance-denied",
        "admin-allowed",
    ],
)
def test_user_directory_permissions(
    client, username, password, expected_status
):
    """AC-09: Only Admin can access the user directory."""
    login(client, username, password)

    response = client.get("/admin/users")
    body = response.get_data(as_text=True)

    assert response.status_code == expected_status

    if expected_status == 403:
        assert "jdoe" not in body
        assert "rsmith" not in body
    else:
        assert "jdoe" in body


# AC-01 to AC-09: Anonymous users cannot access protected functionality.

@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/"),
        ("GET", "/claim/1"),
        ("GET", "/receipt?f=claim-1.txt"),
        ("GET", "/export"),
        ("GET", "/admin/users"),
        ("POST", "/claim/new"),
        ("POST", "/prefs"),
    ],
    ids=[
        "claim-list",
        "claim-detail",
        "receipt",
        "csv-export",
        "user-directory",
        "claim-creation",
        "preferences",
    ],
)
def test_anonymous_users_are_redirected_to_login(client, method, path):
    """AC-01 to AC-09: Protected functionality requires authentication."""
    response = client.open(path, method=method)

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
