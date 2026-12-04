def test_register_login_and_me(client, auth):
    tokens = auth()
    assert tokens["user"]["email"] == "siswa@example.com"
    assert tokens["user"]["npm"] == "22123456"
    assert tokens["user"]["kelas"] == "TI-3A"
    assert tokens["user"]["role"] == "student"
    assert tokens["access_token"]

    login = client.post(
        "/auth/login",
        json={"email": "siswa@example.com", "password": "rahasia123"},
    )
    assert login.status_code == 200

    access = login.get_json()["data"]["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.get_json()["data"]["name"] == "Siswa"


def test_login_with_npm_and_identifier(client, auth):
    auth()

    by_npm = client.post(
        "/auth/login",
        json={"npm": "22123456", "password": "rahasia123"},
    )
    assert by_npm.status_code == 200

    by_identifier = client.post(
        "/auth/login",
        json={"identifier": "22123456", "password": "rahasia123"},
    )
    assert by_identifier.status_code == 200

    by_email_identifier = client.post(
        "/auth/login",
        json={"identifier": "siswa@example.com", "password": "rahasia123"},
    )
    assert by_email_identifier.status_code == 200


def test_duplicate_email_rejected(client, auth):
    auth()
    duplicate = client.post(
        "/auth/register",
        json={
            "npm": "22123457",
            "email": "siswa@example.com",
            "name": "Siswa Lain",
            "kelas": "TI-3B",
            "password": "rahasia123",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.get_json()["error"]["message"] == "Email sudah terdaftar."


def test_duplicate_npm_rejected(client, auth):
    auth()
    duplicate = client.post(
        "/auth/register",
        json={
            "npm": "22123456",
            "email": "lain@example.com",
            "name": "Siswa Lain",
            "kelas": "TI-3B",
            "password": "rahasia123",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.get_json()["error"]["message"] == "NPM sudah terdaftar."


def test_invalid_npm_format_rejected(client):
    response = client.post(
        "/auth/register",
        json={
            "npm": "12AB",
            "email": "baru@example.com",
            "name": "Siswa Baru",
            "kelas": "TI-1A",
            "password": "rahasia123",
        },
    )
    assert response.status_code == 422
    assert response.get_json()["error"]["code"] == "validation_error"


def test_wrong_password_is_generic(client, auth):
    auth()
    response = client.post(
        "/auth/login",
        json={"email": "siswa@example.com", "password": "salah-sekali"},
    )
    assert response.status_code == 401
    assert response.get_json()["error"]["message"] == "Email/NPM atau password salah."


def test_validation_error_uses_envelope(client):
    response = client.post(
        "/auth/register",
        json={"npm": "123", "email": "bukan-email", "name": "x", "kelas": "", "password": "pendek"},
    )
    assert response.status_code == 422
    body = response.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "validation_error"


def test_refresh_token_returns_new_access(client, auth):
    tokens = auth()
    response = client.post(
        "/auth/refresh",
        headers={"Authorization": f"Bearer {tokens['refresh_token']}"},
    )
    assert response.status_code == 200, response.get_json()
    new_access = response.get_json()["data"]["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {new_access}"})
    assert me.status_code == 200


def test_token_lifetime_matches_requirement(app):
    assert app.config["JWT_ACCESS_TOKEN_EXPIRES"].total_seconds() == 15 * 60
    assert app.config["JWT_REFRESH_TOKEN_EXPIRES"].days == 7


def test_register_requires_npm_and_kelas(client):
    response = client.post(
        "/auth/register",
        json={"email": "tanpa-npm@example.com", "name": "Tanpa NPM", "password": "rahasia123"},
    )
    assert response.status_code == 422
    details = response.get_json()["error"]["details"]
    assert "npm" in details and "kelas" in details


def test_me_requires_token(client):
    response = client.get("/auth/me")
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "missing_token"
