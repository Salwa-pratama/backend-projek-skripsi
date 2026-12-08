"""add badge catalog and user badges (fase 2B)

Revision ID: b7d2e4f6a8c1
Revises: 9f1c2d3e4a5b
Create Date: 2026-12-08 09:30:00.000000

Migrasi aditif: hanya menambah tabel `badges` dan `user_badges`.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b7d2e4f6a8c1'
down_revision = '9f1c2d3e4a5b'
branch_labels = None
depends_on = None


BADGE_SEED = (
    {
        "slug": "first_quest",
        "title": "Langkah Pertama",
        "description": "Lulus misi pertamamu.",
        "icon": "flag",
        "tier": "bronze",
        "rule_kind": "quest_passed",
        "threshold": 1,
        "sort_order": 1,
    },
    {
        "slug": "streak_7",
        "title": "Konsisten Seminggu",
        "description": "Belajar 7 hari berturut-turut.",
        "icon": "local_fire_department",
        "tier": "silver",
        "rule_kind": "streak",
        "threshold": 7,
        "sort_order": 2,
    },
    {
        "slug": "level_5",
        "title": "Ahli Muda",
        "description": "Capai level 5.",
        "icon": "military_tech",
        "tier": "gold",
        "rule_kind": "level",
        "threshold": 5,
        "sort_order": 3,
    },
)


def upgrade():
    op.create_table(
        'badges',
        sa.Column('slug', sa.String(length=60), nullable=False),
        sa.Column('title', sa.String(length=120), nullable=False),
        sa.Column('description', sa.String(length=255), nullable=False),
        sa.Column('icon', sa.String(length=60), nullable=False),
        sa.Column('tier', sa.String(length=20), nullable=False),
        sa.Column('rule_kind', sa.String(length=40), nullable=False),
        sa.Column('threshold', sa.Integer(), nullable=False),
        sa.Column('sort_order', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('slug'),
    )

    op.create_table(
        'user_badges',
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('badge_slug', sa.String(length=60), nullable=False),
        sa.Column('unlocked_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['badge_slug'], ['badges.slug'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id', 'badge_slug'),
    )
    with op.batch_alter_table('user_badges', schema=None) as batch_op:
        batch_op.create_index('ix_user_badges_user_id', ['user_id'], unique=False)

    badges = sa.table(
        'badges',
        sa.column('slug', sa.String),
        sa.column('title', sa.String),
        sa.column('description', sa.String),
        sa.column('icon', sa.String),
        sa.column('tier', sa.String),
        sa.column('rule_kind', sa.String),
        sa.column('threshold', sa.Integer),
        sa.column('sort_order', sa.Integer),
    )
    op.bulk_insert(badges, list(BADGE_SEED))


def downgrade():
    with op.batch_alter_table('user_badges', schema=None) as batch_op:
        batch_op.drop_index('ix_user_badges_user_id')

    op.drop_table('user_badges')
    op.drop_table('badges')
