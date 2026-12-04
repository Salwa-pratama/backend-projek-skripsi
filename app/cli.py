"""Perintah CLI: seed kurikulum, buat admin, ekspor OpenAPI."""

import json

import click
from flask import current_app
from flask.cli import with_appcontext

from .extensions import api, db
from .models.content import Chapter, Section
from .models.user import User


@click.command("seed-corpus")
@with_appcontext
def seed_corpus():
    """Seed chapters & sections dari corpus_metadata_v2.json (idempotent)."""
    path = current_app.config["CORPUS_METADATA_PATH"]
    with open(path, "r", encoding="utf-8") as handle:
        corpus = json.load(handle)

    chapters = {chapter.slug: chapter for chapter in db.session.scalars(db.select(Chapter)).all()}
    sections = {section.label: section for section in db.session.scalars(db.select(Section)).all()}
    chapter_order: dict[str, int] = {}
    section_order: dict[str, int] = {}

    created_chapters = 0
    updated_sections = 0

    for index, item in enumerate(corpus):
        label = item["label"]
        if "::" not in label:
            click.echo(f"skip label tidak valid: {label}")
            continue
        chapter_slug = label.split("::", 1)[0]

        chapter = chapters.get(chapter_slug)
        if chapter is None:
            chapter_order[chapter_slug] = len(chapter_order)
            chapter = Chapter(
                slug=chapter_slug,
                title=item["chapter_title"],
                order_index=chapter_order[chapter_slug],
            )
            db.session.add(chapter)
            db.session.flush()
            chapters[chapter_slug] = chapter
            created_chapters += 1

        order = section_order.get(chapter_slug, 0)
        section_order[chapter_slug] = order + 1

        section = sections.get(label)
        if section is None:
            section = Section(
                label=label,
                section_slug=label.split("::", 1)[1],
                chapter_slug=chapter_slug,
                chapter_title=item["chapter_title"],
                title=item["section_title"],
                url=item["url"],
                body=item["text"],
                order_index=order,
                chapter_id=chapter.id,
            )
            db.session.add(section)
            sections[label] = section
        else:
            section.title = item["section_title"]
            section.url = item["url"]
            section.body = item["text"]
            section.chapter_title = item["chapter_title"]
            section.order_index = order
            section.chapter_id = chapter.id
            updated_sections += 1

    db.session.commit()
    click.echo(
        f"Selesai: {len(chapters)} bab, {len(sections)} section "
        f"(baru {created_chapters} bab, update {updated_sections} section)."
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
    app.cli.add_command(seed_corpus)
    app.cli.add_command(create_admin)
    app.cli.add_command(export_openapi)
