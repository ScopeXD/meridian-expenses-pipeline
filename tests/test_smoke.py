def test_jane_sees_only_her_claims(client):
    response = client.post(
        "/login",
        data={"username": "jdoe", "password": "password1"},
        follow_redirects=True,
    )

    assert response.status_code == 200

    page = response.get_data(as_text=True)

    assert "Dublin Coach" in page
    assert "Aer Lingus" in page

    assert "Tesco" not in page
    assert "Hotel Riu" not in page
    assert "Amazon" not in page