"""Fixture test: app SQLite in-memory + pipeline AI palsu."""

import pytest

from app import create_app
from app.extensions import db
from app.modules.ai.types import AnswerResult, Source

FAKE_SOURCE = Source(
    label="percabangan::if-statements",
    section_title="Statements if",
    chapter_title="Percabangan",
    url="/home/materi/percabangan/if-statements",
    score=0.87,
    text="Statement if dipakai untuk menjalankan blok kode ketika kondisi bernilai benar.",
)


class FakeAIPipeline:
    enabled = True

    def answer(self, query: str) -> AnswerResult:
        return AnswerResult(
            answer="If dipakai saat kamu butuh memilih jalur kode. Coba tulis satu kondisi sederhana dulu ya.",
            sources=[FAKE_SOURCE],
            status="ok",
            latency_ms=12,
            model="fake-qwen",
            usage={"prompt_tokens": 10, "completion_tokens": 20},
        )

    def status(self) -> dict:
        return {"enabled": True, "sbert_loaded": False, "llm_mock": True}


@pytest.fixture()
def app():
    application = create_app("testing")
    application.extensions["ai"] = FakeAIPipeline()
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth(client):
    def _register(
        email="siswa@example.com",
        name="Siswa",
        password="rahasia123",
        npm="22123456",
        kelas="TI-3A",
    ):
        response = client.post(
            "/auth/register",
            json={
                "npm": npm,
                "email": email,
                "name": name,
                "kelas": kelas,
                "password": password,
            },
        )
        assert response.status_code == 201, response.get_json()
        return response.get_json()["data"]

    return _register


@pytest.fixture()
def headers(auth):
    tokens = auth()
    return {"Authorization": f"Bearer {tokens['access_token']}"}
