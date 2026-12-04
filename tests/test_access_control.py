
import pytest


def login(client, username, password):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=True,
    )


# AC-01: Users can see their own claims only.

@pytest.mark.parametrize(
    "username,password,own_claim,other_claim",
    [
        ("jdoe", "password1", "Dublin Coach", "Tesco"),
        ("achen", "Summer2026", "Hotel Riu", "Dublin Coach"),
        ("admin", "admin", "Amazon", "Dublin Coach"),
    ],
)
def test_users_see_only_their_own_claims(
    client, username, password, own_claim, other_claim
):
    login(client, username, password)

    response = client.get("/")

    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert own_claim in page
    assert other_claim not in page


# AC-02: Users can view their own claims.

@pytest.mark.parametrize(
    "username,password,claim_id",
    [
        ("jdoe", "password1", 1),
        ("achen", "Summer2026", 4),
        ("admin", "admin", 5),
    ],
)
def test_users_can_view_their_own_claim(client, username, password, claim_id):
    login(client, username, password)

    response = client.get(f"/claim/{claim_id}")

    assert response.status_code == 200


# AC-03: Only Finance can view another user's claim.

@pytest.mark.parametrize(
    "username,password,claim_id,expected_status",
    [
        ("jdoe", "password1", 3, 403),
        ("achen", "Summer2026", 1, 200),
        ("admin", "admin", 1, 403),
    ],
)
def test_access_to_another_users_claim(
    client, username, password, claim_id, expected_status
):
    login(client, username, password)

    response = client.get(f"/claim/{claim_id}")

    assert response.status_code == expected_status


# AC-04: Users can download their own receipts.

@pytest.mark.parametrize(
    "username,password,claim_id",
    [
        ("jdoe", "password1", 1),
        ("achen", "Summer2026", 4),
        ("admin", "admin", 5),
    ],
)
def test_users_can_download_their_own_receipts(
    client, username, password, claim_id
):
    login(client, username, password)

    response = client.get(f"/receipt?f=claim-{claim_id}.txt")

    assert response.status_code == 200


# AC-05: Only Finance can download another user's receipt.

@pytest.mark.parametrize(
    "username,password,claim_id,expected_status",
    [
        ("jdoe", "password1", 3, 403),
        ("achen", "Summer2026", 1, 200),
        ("admin", "admin", 1, 403),
    ],
)
def test_access_to_another_users_receipt(
    client, username, password, claim_id, expected_status
):
    login(client, username, password)

    response = client.get(f"/receipt?f=claim-{claim_id}.txt")

    assert response.status_code == expected_status


# AC-06: All authenticated roles can create claims.

@pytest.mark.parametrize(
    "username,password",
    [
        ("jdoe", "password1"),
        ("achen", "Summer2026"),
        ("admin", "admin"),
    ],
)
def test_authenticated_users_can_create_claims(client, username, password):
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
)
def test_csv_export_permissions(
    client, username, password, expected_status
):
    login(client, username, password)

    response = client.get("/export")

    assert response.status_code == expected_status

    if expected_status == 200:
        assert response.mimetype == "text/csv"


# AC-08: All authenticated roles can save their own preferences.

@pytest.mark.parametrize(
    "username,password",
    [
        ("jdoe", "password1"),
        ("achen", "Summer2026"),
        ("admin", "admin"),
    ],
)
def test_authenticated_users_can_save_preferences(client, username, password):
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
)
def test_user_directory_permissions(
    client, username, password, expected_status
):
    login(client, username, password)

    response = client.get("/admin/users")

    assert response.status_code == expected_status


# Anonymous users cannot access protected functionality.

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
)
def test_anonymous_users_are_redirected_to_login(client, method, path):
    response = client.open(path, method=method)

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
