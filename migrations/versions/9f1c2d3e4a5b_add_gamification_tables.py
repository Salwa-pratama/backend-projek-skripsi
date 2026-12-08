"""add gamification tables

Revision ID: 9f1c2d3e4a5b
Revises: 73ca14f51049
Create Date: 2026-12-06 06:15:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '9f1c2d3e4a5b'
down_revision = '73ca14f51049'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'user_gamification',
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('focus_xp', sa.Integer(), nullable=False),
        sa.Column('coins', sa.Integer(), nullable=False),
        sa.Column('level', sa.Integer(), nullable=False),
        sa.Column('daily_streak', sa.Integer(), nullable=False),
        sa.Column('longest_streak', sa.Integer(), nullable=False),
        sa.Column('last_active_date', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id'),
    )
    with op.batch_alter_table('user_gamification', schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f('ix_user_gamification_focus_xp'), ['focus_xp'], unique=False
        )

    op.create_table(
        'user_quest_progress',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('quest_slug', sa.String(length=120), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('best_passed_at', sa.DateTime(), nullable=True),
        sa.Column('xp_awarded', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'quest_slug', name='uq_user_quest_progress'),
    )
    with op.batch_alter_table('user_quest_progress', schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f('ix_user_quest_progress_user_id'), ['user_id'], unique=False
        )

    op.create_table(
        'gamification_events',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('kind', sa.String(length=40), nullable=False),
        sa.Column('ref', sa.String(length=120), nullable=False),
        sa.Column('amount', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'kind', 'ref', name='uq_gamification_event'),
    )
    with op.batch_alter_table('gamification_events', schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f('ix_gamification_events_created_at'), ['created_at'], unique=False
        )
        batch_op.create_index(
            'ix_gamification_events_user_created', ['user_id', 'created_at'], unique=False
        )


def downgrade():
    with op.batch_alter_table('gamification_events', schema=None) as batch_op:
        batch_op.drop_index('ix_gamification_events_user_created')
        batch_op.drop_index(batch_op.f('ix_gamification_events_created_at'))

    op.drop_table('gamification_events')

    with op.batch_alter_table('user_quest_progress', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_user_quest_progress_user_id'))

    op.drop_table('user_quest_progress')

    with op.batch_alter_table('user_gamification', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_user_gamification_focus_xp'))

    op.drop_table('user_gamification')
