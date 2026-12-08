"""Perintah CLI: seed kurikulum, buat admin, ekspor OpenAPI."""

import json

import click
from flask import current_app
from flask.cli import with_appcontext

from .extensions import api, db
from .models.user import User


@click.command("seed-corpus")
@with_appcontext
def seed_corpus():
    """Seed chapters & sections dari corpus_metadata_v2.json (idempotent)."""
    path = current_app.config["CORPUS_METADATA_PATH"]
    with open(path, "r", encoding="utf-8") as handle:
        corpus = json.load(handle)

    from .modules.corpus_sync.seed import seed_from_documents

    result = seed_from_documents(corpus)
    click.echo(
        f"Selesai: {result['chapters']} bab, {result['sections']} section "
        f"(baru {result['created_chapters']} bab, "
        f"baru {result['created_sections']} section, "
        f"update {result['updated_sections']} section)."
    )


@click.command("sync-corpus")
@click.option("--apply", "apply_changes", is_flag=True, help="Tulis perubahan (default dry-run).")
@click.option("--no-embed", is_flag=True, help="Lewati hitung ulang embeddings.")
@with_appcontext
def sync_corpus(apply_changes, no_embed):
    """Sinkronkan korpus frontend -> artefak retrieval + seed DB.

    Tidak mereset volume MySQL: hanya menambah/memperbarui baris bab dan section.
    """
    from .modules.corpus_sync.seed import seed_from_documents
    from .modules.corpus_sync.service import sync

    summary = sync(
        corpus_dir=current_app.config["CORPUS_SOURCE_DIR"],
        artifacts_dir=current_app.config["AI_ARTIFACTS_DIR"],
        apply=apply_changes,
        embed=not no_embed,
        logger=lambda level, message: click.echo(f"[{level}] {message}"),
    )
    click.echo(
        f"status={summary['status']} total={summary['total']} "
        f"berubah={len(summary['changed'])} baru={len(summary['added'])} "
        f"hilang={len(summary['removed'])}"
    )
    if apply_changes and summary["status"] == "applied":
        path = current_app.config["CORPUS_METADATA_PATH"]
        with open(path, "r", encoding="utf-8") as handle:
            corpus = json.load(handle)
        seeded = seed_from_documents(corpus)
        click.echo(
            f"[seed] {seeded['sections']} section, update {seeded['updated_sections']}"
        )


@click.command("create-admin")
@click.option("--email", prompt=True)
@click.option("--name", prompt=True)
@click.option("--npm", default=None, help="Opsional untuk admin.")
@click.option("--kelas", default=None, help="Opsional untuk admin.")
@click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
@with_appcontext
def create_admin(email, name, password, npm, kelas):
    """Buat akun admin (NPM/kelas opsional untuk admin)."""
    if db.session.scalars(db.select(User).where(User.email == email.lower())).first():
        raise click.ClickException("Email sudah terdaftar.")
    if npm and db.session.scalars(db.select(User).where(User.npm == npm)).first():
        raise click.ClickException("NPM sudah terdaftar.")

    user = User(
        email=email.lower(),
        name=name,
        npm=npm or None,
        kelas=kelas or None,
        role="admin",
        password_hash="",
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    click.echo(f"Admin {user.email} dibuat.")


@click.command("seed-quests")
@with_appcontext
def seed_quests():
    """Sinkronkan 5 misi + studi kasus ke tabel quests (idempotent)."""
    from .modules.execution.quests import seed_quests as _seed

    result = _seed()
    click.echo(
        f"Selesai: {result['created']} baru, {result['updated']} diperbarui, "
        f"{result['unchanged']} tetap."
    )

@click.command("seed-badges")
@with_appcontext
def seed_badges():
    """Sinkronkan 3 badge katalog fase 2B (idempotent)."""
    from .modules.gamification.seed import seed_badges as _seed

    result = _seed()
    click.echo(
        f"Selesai: {result['created']} baru, {result['updated']} diperbarui, "
        f"{result['unchanged']} tetap."
    )


@click.command("seed-store")
@with_appcontext
def seed_store():
    """Sinkronkan 10 item katalog toko fase 2C (idempotent)."""
    from .modules.store.seed import seed_store_items as _seed

    result = _seed()
    click.echo(
        f"Selesai: {result['created']} baru, {result['updated']} diperbarui, "
        f"{result['unchanged']} tetap."
    )


@click.command("openapi")
@click.option("--output", default="openapi.json", help="Path file output.")
@with_appcontext
def export_openapi(output):
    """Ekspor spesifikasi OpenAPI ke file (untuk frontend & lampiran)."""
    spec = api.spec.to_dict()
    with open(output, "w", encoding="utf-8") as handle:
        json.dump(spec, handle, indent=2)
    click.echo(f"OpenAPI ditulis ke {output}")


def register_cli(app) -> None:
    app.cli.add_command(seed_quests)
    app.cli.add_command(seed_badges)
    app.cli.add_command(seed_store)
    app.cli.add_command(seed_corpus)
    app.cli.add_command(sync_corpus)
    app.cli.add_command(create_admin)
    app.cli.add_command(export_openapi)
