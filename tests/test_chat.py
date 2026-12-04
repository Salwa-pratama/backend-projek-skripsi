def _create_session(client, headers, title=None):
    response = client.post(
        "/chat/sessions",
        json={"title": title} if title else {},
        headers=headers,
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()["data"]


def test_chat_flow_persists_messages(client, headers):
    session = _create_session(client, headers)
    assert session["title"] == "Sesi belajar"

    reply = client.post(
        f"/chat/sessions/{session['id']}/messages",
        json={"message": "aku bingung cara kerja if"},
        headers=headers,
    )
    assert reply.status_code == 200, reply.get_json()
    data = reply.get_json()["data"]
    assert data["status"] == "ok"
    assert data["sources"][0]["label"] == "percabangan::if-statements"
    assert data["answer"].startswith("If dipakai")

    messages = client.get(f"/chat/sessions/{session['id']}/messages", headers=headers)
    assert messages.status_code == 200
    body = messages.get_json()
    assert body["meta"]["total"] == 2
    assert [m["role"] for m in body["data"]] == ["user", "assistant"]


def test_session_title_follows_first_message(client, headers):
    session = _create_session(client, headers)
    client.post(
        f"/chat/sessions/{session['id']}/messages",
        json={"message": "apa itu list di python"},
        headers=headers,
    )
    detail = client.get(f"/chat/sessions/{session['id']}", headers=headers)
    assert detail.get_json()["data"]["title"] == "apa itu list di python"


def test_user_cannot_read_other_users_session(client, auth):
    owner = auth()
    intruder = auth(email="lain@example.com", name="Lain", npm="22123457")
    session = _create_session(
        client,
        {"Authorization": f"Bearer {owner['access_token']}"},
    )

    response = client.get(
        f"/chat/sessions/{session['id']}/messages",
        headers={"Authorization": f"Bearer {intruder['access_token']}"},
    )
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "not_found"


def test_feedback_only_for_assistant_message(client, headers):
    session = _create_session(client, headers)
    reply = client.post(
        f"/chat/sessions/{session['id']}/messages",
        json={"message": "jelaskan for loop"},
        headers=headers,
    ).get_json()["data"]

    feedback = client.post(
        "/feedback",
        json={"message_id": reply["message_id"], "rating": 5, "comment": "jelas"},
        headers=headers,
    )
    assert feedback.status_code == 201, feedback.get_json()
    assert feedback.get_json()["data"]["rating"] == 5

    messages = client.get(f"/chat/sessions/{session['id']}/messages", headers=headers).get_json()
    user_message_id = messages["data"][0]["id"]
    invalid = client.post(
        "/feedback",
        json={"message_id": user_message_id, "rating": 3},
        headers=headers,
    )
    assert invalid.status_code == 422
    assert invalid.get_json()["error"]["code"] == "validation_error"
