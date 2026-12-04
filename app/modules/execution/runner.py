"""Runner Python + validasi AST untuk misi kurikulum.

Isolasi: subprocess dengan ``ulimit`` (CPU, memori, ukuran file, jumlah proses),
environment minimal, direktori kerja sementara, dan pembunuhan process-group
saat melewati batas waktu.

Ini BUKAN sandbox keras. Untuk produksi, pertimbangkan container tanpa network.
"""

from __future__ import annotations

import ast
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .quests import quest_for

# Modul yang boleh diimpor mahasiswa. Di luar ini ditolak sebelum eksekusi.
ALLOWED_IMPORTS = {
    "math",
    "random",
    "string",
    "itertools",
    "collections",
    "functools",
    "fractions",
    "decimal",
    "statistics",
    "datetime",
    "json",
    "re",
    "typing",
}

# Builtin berbahaya / bisa dipakai keluar dari sandbox.
FORBIDDEN_CALLS = {
    "open",
    "input",
    "eval",
    "exec",
    "compile",
    "__import__",
    "getattr",
    "setattr",
    "delattr",
    "globals",
    "locals",
    "vars",
    "breakpoint",
}

CPU_SECONDS = 4
WALL_TIMEOUT_SECONDS = 3.5
MEMORY_KB = 256 * 1024
FILE_SIZE_KB = 1024
MAX_OUTPUT_CHARS = 20_000


class EvaluateError(Exception):
    """Error tak terduga saat evaluasi kode."""


class ForbiddenCodeError(ValueError):
    """Kode memakai import/builtin yang tidak diizinkan."""


def translate_syntax_error(msg: str) -> str:
    msg_lower = msg.lower()
    if "expected ':'" in msg_lower:
        return "Tanda titik dua (:) tidak ditemukan di akhir baris pernyataan."
    if "unexpected indent" in msg_lower:
        return "Indentasi tidak terduga. Pastikan spasi sejajar dengan rapi."
    if "expected an indented block" in msg_lower:
        return "Blok berindentasi diharapkan setelah tanda titik dua (:)."
    if "invalid syntax" in msg_lower:
        return "Sintaks tidak valid. Periksa kembali penulisan kata kunci, tanda kurung, atau tanda petik."
    if "unterminated string literal" in msg_lower:
        return "Tanda petik string belum ditutup dengan benar."
    if "was never closed" in msg_lower:
        return "Tanda kurung buka belum ditutup dengan tanda kurung tutup pasangannya."
    return msg


def _node_name(node: ast.AST) -> str:
    return type(node).__name__


def check_allowed(tree: ast.AST) -> None:
    """Tolak import dan builtin berbahaya sebelum kode dijalankan."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                module = alias.name.split(".", 1)[0]
                if module not in ALLOWED_IMPORTS:
                    raise ForbiddenCodeError(
                        f"Import '{module}' tidak diizinkan. "
                        f"Modul yang boleh: {', '.join(sorted(ALLOWED_IMPORTS))}."
                    )
        elif isinstance(node, ast.ImportFrom):
            module = (node.module or "").split(".", 1)[0]
            if module not in ALLOWED_IMPORTS:
                raise ForbiddenCodeError(
                    f"Import '{module}' tidak diizinkan. "
                    f"Modul yang boleh: {', '.join(sorted(ALLOWED_IMPORTS))}."
                )
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in FORBIDDEN_CALLS:
                raise ForbiddenCodeError(
                    f"Pemanggilan '{node.func.id}()' tidak diizinkan di sandbox."
                )
        elif isinstance(node, ast.Name) and node.id.startswith("__"):
            raise ForbiddenCodeError(
                "Akses nama internal (diawali '__') tidak diizinkan di sandbox."
            )
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise ForbiddenCodeError(
                "Akses atribut internal (diawali '__') tidak diizinkan di sandbox."
            )


def analyze_ast(code: str, required_nodes: list[str]) -> dict:
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return {
            "syntaxValid": False,
            "syntaxError": {
                "message": translate_syntax_error(exc.msg or "Kesalahan sintaksis"),
                "raw": exc.msg,
                "line": exc.lineno or 1,
                "offset": exc.offset or 1,
                "text": exc.text.strip() if exc.text else "",
            },
            "nodesFound": [],
            "requiredNodes": required_nodes,
            "missingNodes": required_nodes,
            "hasAllRequiredNodes": False,
            "astTree": "",
            "summary": "Kode mengalami kesalahan sintaksis sebelum dapat diproses.",
        }

    check_allowed(tree)

    found_nodes: set[str] = set()
    node_details: list[str] = []
    for node in ast.walk(tree):
        found_nodes.add(_node_name(node))
        if isinstance(node, ast.FunctionDef):
            node_details.append(f"Fungsi: def {node.name}()")
        elif isinstance(node, ast.ClassDef):
            node_details.append(f"Kelas: class {node.name}")
        elif isinstance(node, ast.For):
            node_details.append("Perulangan: loop 'for'")
        elif isinstance(node, ast.While):
            node_details.append("Perulangan: loop 'while'")
        elif isinstance(node, ast.If):
            node_details.append("Percabangan: pernyataan 'if'")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            node_details.append(f"Panggilan: {node.func.id}()")

    missing = [node for node in required_nodes if node not in found_nodes]
    return {
        "syntaxValid": True,
        "syntaxError": None,
        "nodesFound": sorted(found_nodes),
        "nodeDetails": list(dict.fromkeys(node_details))[:8],
        "requiredNodes": required_nodes,
        "missingNodes": missing,
        "hasAllRequiredNodes": len(missing) == 0,
        "astTree": ast.dump(tree, indent=2),
        "summary": "Pohon sintaks valid dan berhasil dibedah oleh modul AST.",
    }


def _truncate(text: str) -> str:
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    return text[:MAX_OUTPUT_CHARS] + "\n...[output dipotong]"


def execute_code(code: str) -> dict:
    """Jalankan kode di subprocess terbatas. Tidak pernah melempar error runtime."""
    with tempfile.TemporaryDirectory(prefix="pyjourney-run-") as workdir:
        script = Path(workdir) / "solution.py"
        script.write_text(code, encoding="utf-8")

        command = [
            "/bin/sh",
            "-c",
            (
                f"ulimit -t {CPU_SECONDS}; "
                f"ulimit -v {MEMORY_KB}; "
                f"ulimit -f {FILE_SIZE_KB}; "
                f"ulimit -u 32 2>/dev/null; "
                f'exec "{sys.executable}" -I -S "{script}"'
            ),
        ]
        env = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "PYTHONIOENCODING": "utf-8",
            "HOME": workdir,
            "TMPDIR": workdir,
            "LANG": "C.UTF-8",
        }

        started = time.monotonic()
        proc = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=workdir,
            env=env,
            start_new_session=True,
        )

        timed_out = False
        try:
            stdout, stderr = proc.communicate(timeout=WALL_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                import os
                import signal

                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            stdout, stderr = proc.communicate()

        elapsed = time.monotonic() - started
        # RLIMIT_CPU bisa membunuh proses (SIGKILL/SIGXCPU) sebelum wall timeout.
        if proc.returncode in (-9, -24) and elapsed >= WALL_TIMEOUT_SECONDS * 0.8:
            timed_out = True

        return {
            "timedOut": timed_out,
            "exitCode": proc.returncode,
            "stdout": _truncate(stdout.decode("utf-8", errors="replace")),
            "stderr": _truncate(stderr.decode("utf-8", errors="replace")),
        }


def _error_payload(message: str, ast_analysis: dict) -> dict:
    return {
        "success": False,
        "stdout": "",
        "stderr": message,
        "timedOut": False,
        "ast": ast_analysis,
        "outputMatches": False,
        "passed": False,
        "feedback": message,
    }


def evaluate(code: str, chapter_slug: str | None = None) -> dict:
    """Analisis + jalankan kode, kembalikan bentuk respons yang dipakai FE."""
    quest = quest_for(chapter_slug)
    required_nodes = list(quest["required_nodes"]) if quest else []
    expected_snippet = quest["expected_output_snippet"] if quest else ""

    if not code.strip():
        return _error_payload(
            "Editor masih kosong. Ketikkan kode Python Anda terlebih dahulu.",
            {
                "syntaxValid": False,
                "syntaxError": {"message": "Kode kosong", "line": 1},
                "nodesFound": [],
                "requiredNodes": required_nodes,
                "missingNodes": required_nodes,
                "hasAllRequiredNodes": False,
                "astTree": "",
                "summary": "Kode kosong.",
            },
        )

    try:
        ast_analysis = analyze_ast(code, required_nodes)
    except ForbiddenCodeError as exc:
        return _error_payload(
            str(exc),
            {
                "syntaxValid": True,
                "syntaxError": None,
                "nodesFound": [],
                "requiredNodes": required_nodes,
                "missingNodes": required_nodes,
                "hasAllRequiredNodes": False,
                "astTree": "",
                "summary": "Kode ditolak oleh pemeriksaan keamanan sandbox.",
            },
        )

    if not ast_analysis["syntaxValid"]:
        return _error_payload(
            ast_analysis["syntaxError"]["message"],
            ast_analysis,
        )

    run_res = execute_code(code)
    stdout = run_res["stdout"]
    stderr = run_res["stderr"]
    exit_ok = run_res["exitCode"] == 0 and not run_res["timedOut"]

    output_match = True
    if expected_snippet and exit_ok:
        output_match = expected_snippet.lower() in stdout.lower()

    has_required = ast_analysis["hasAllRequiredNodes"]
    passed = exit_ok and has_required and output_match

    feedback_parts: list[str] = []
    if passed:
        feedback_parts.append(
            "🎉 Luar biasa! Seluruh konstruksi algoritma terverifikasi oleh modul AST "
            "dan luaran program sesuai instruksi!"
        )
    else:
        if run_res["timedOut"]:
            feedback_parts.append(
                "⚠️ Waktu eksekusi habis. Kemungkinan ada loop tanpa henti."
            )
        elif not exit_ok:
            feedback_parts.append("⚠️ Program mengalami kesalahan saat dijalankan (Runtime Error).")
        if not has_required:
            missing_names = [f"ast.{m}" for m in ast_analysis["missingNodes"]]
            feedback_parts.append(
                f"⚠️ Konstruksi algoritma belum lengkap. Anda belum menggunakan: {', '.join(missing_names)}."
            )
        elif not output_match and expected_snippet:
            feedback_parts.append(
                f"⚠️ Hasil luaran program belum mencakup nilai yang diharapkan ('{expected_snippet}')."
            )

    return {
        "success": exit_ok,
        "stdout": stdout,
        "stderr": stderr,
        "timedOut": run_res["timedOut"],
        "ast": ast_analysis,
        "outputMatches": output_match,
        "passed": passed,
        "feedback": " ".join(feedback_parts),
    }
