"""Test modul execution: AST analysis, sandbox, endpoint /execution/run."""

import time

from app.modules.execution.runner import analyze_ast, evaluate
from app.modules.execution.quests import quest_for


def test_quest_data_loaded():
    for slug in [
        "variabel-dan-tipe-data",
        "percabangan",
        "perulangan",
        "fungsi",
        "list-dan-dictionary",
        "percabangan-warung-pintar",
    ]:
        quest = quest_for(slug)
        assert quest is not None
        assert quest["required_nodes"]


def test_seed_quests_idempotent(app):
    from app.extensions import db
    from app.models.quest import Quest
    from app.modules.execution.quests import seed_quests

    with app.app_context():
        first = seed_quests()
        second = seed_quests()
        assert first["created"] == 6
        assert second == {"created": 0, "updated": 0, "unchanged": 6}
        assert db.session.query(Quest).count() == 6

        from app.modules.execution.quests import quest_for as quest_for_db

        quest = quest_for_db("percabangan-warung-pintar")
        assert quest is not None
        assert "If" in quest["required_nodes"]


def test_analyze_ast_valid_code():
    analysis = analyze_ast("alas = 12\nprint(alas)\n", ["Assign", "Call"])
    assert analysis["syntaxValid"] is True
    assert "Assign" in analysis["nodesFound"]
    assert analysis["hasAllRequiredNodes"] is True


def test_analyze_ast_syntax_error():
    analysis = analyze_ast("def broken(:\n    pass\n", ["FunctionDef"])
    assert analysis["syntaxValid"] is False
    assert analysis["syntaxError"]["line"] >= 1
    assert analysis["hasAllRequiredNodes"] is False


def test_evaluate_correct_solution_passes():
    result = evaluate(
        "alas = 12\ntinggi = 8\nluas = 0.5 * alas * tinggi\nprint(luas)\n",
        "variabel-dan-tipe-data",
    )
    assert result["success"] is True
    assert result["outputMatches"] is True
    assert result["passed"] is True
    assert "48.0" in result["stdout"]


def test_evaluate_wrong_output_not_passed():
    result = evaluate(
        "alas = 1\ntinggi = 1\nluas = alas * tinggi\nprint(luas)\n",
        "variabel-dan-tipe-data",
    )
    assert result["success"] is True
    assert result["outputMatches"] is False
    assert result["passed"] is False


def test_evaluate_missing_required_nodes():
    result = evaluate("print(1 + 1)\n", "percabangan")
    assert result["passed"] is False
    assert result["ast"]["missingNodes"]


def test_evaluate_syntax_error_returns_feedback():
    result = evaluate("def broken(:\n", None)
    assert result["success"] is False
    assert result["ast"]["syntaxValid"] is False
    assert result["feedback"]


def test_evaluate_forbidden_import_rejected():
    result = evaluate("import os\nprint(os.name)\n", None)
    assert result["success"] is False
    assert "tidak diizinkan" in result["stderr"]


def test_evaluate_forbidden_builtin_rejected():
    result = evaluate("eval('1 + 1')\n", None)
    assert result["success"] is False
    assert "tidak diizinkan" in result["stderr"]


def test_evaluate_infinite_loop_times_out():
    started = time.monotonic()
    result = evaluate("while True:\n    pass\n", None)
    elapsed = time.monotonic() - started
    assert result["timedOut"] is True
    assert result["passed"] is False
    assert elapsed < 10


def test_evaluate_warung_pintar_case():
    code = (
        "total_belanja = 75000\n"
        "uang_bayar = 100000\n"
        "if total_belanja >= 50000:\n"
        "    diskon = 0.10 * total_belanja\n"
        "else:\n"
        "    diskon = 0\n"
        "total_akhir = total_belanja - diskon\n"
        "print(f'Total: {total_akhir}')\n"
        "print('Kembalian', uang_bayar - total_akhir)\n"
    )
    result = evaluate(code, "percabangan-warung-pintar")
    assert result["success"] is True
    assert result["passed"] is True


def test_run_endpoint_requires_auth(client):
    response = client.post("/execution/run", json={"code": "print(1)"})
    assert response.status_code == 401


def test_run_endpoint_success(client, headers):
    response = client.post(
        "/execution/run",
        json={"code": "print('halo')", "chapterSlug": None},
        headers=headers,
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["success"] is True
    assert "halo" in body["stdout"]


def test_run_endpoint_rejects_non_string_code(client, headers):
    response = client.post(
        "/execution/run",
        json={"code": 123},
        headers=headers,
    )
    assert response.status_code == 422
