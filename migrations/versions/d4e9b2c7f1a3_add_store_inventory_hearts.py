"""add store catalog, inventory, and hearts (fase 2C)

Revision ID: d4e9b2c7f1a3
Revises: b7d2e4f6a8c1
Create Date: 2026-12-08 12:00:00.000000

Migrasi aditif: store_items, user_inventory, user_hearts + seed 10 item.
"""
from alembic import op
import sqlalchemy as sa


revision = 'd4e9b2c7f1a3'
down_revision = 'b7d2e4f6a8c1'
branch_labels = None
depends_on = None


STORE_SEED = (
    ("dracula-pro", "theme", "Dracula Cyber Pro", "Palet ungu gelap misterius dengan kontras sintaks neon tajam.", 500, "palette", 1, None, None),
    ("monokai-cyber", "theme", "Monokai Vivid Retro", "Warna klasik programmer: latar arang dengan aksen kuning dan hijau limau.", 450, "palette", 2, None, None),
    ("matrix-terminal", "theme", "Hacker Matrix 1999", "Nuansa hijau CRT fosfor retro dengan efek scanline ala mainframe.", 600, "terminal", 3, None, None),
    ("nord-arctic", "theme", "Nord Deep Arctic", "Kombinasi biru laut dalam dan aksen frost yang menenangkan.", 400, "ac_unit", 4, None, None),
    ("badge-debugger", "accessory", 'Badge Gelar: "Guru Debugger"', "Lencana kaca pembesar emas di samping namamu pada papan peringkat.", 800, "search", 5, None, None),
    ("cyber-snake-hat", "accessory", "Topi Cyber Snake Maskot", "Topi visor berornamen ular Python digital untuk foto profilmu.", 1000, "smart_toy", 6, None, None),
    ("streak-freeze", "booster", "Pelindung Streak (Freeze)", "Melindungi streak dari reset saat terpaksa libur koding 1 hari.", 200, "ac_unit", 7, "streak_freeze", None),
    ("xp-potion", "booster", "Ramuan 2x XP (15 Menit)", "Mendapatkan 2x XP dari misi yang lulus selama 15 menit.", 150, "science", 8, "xp_boost", 15),
    ("refill-hearts", "booster", "Isi Penuh Nyawa (5/5)", "Mengembalikan semua nyawa seketika agar bebas mencoba lagi.", 350, "favorite", 9, "hearts_refill", None),
    ("infinite-hearts", "booster", "Nyawa Tanpa Batas (1 Jam)", "SyntaxError tidak akan mengurangi nyawa selama 60 menit.", 450, "all_inclusive", 10, "hearts_unlimited", 60),
)


def upgrade():
    op.create_table(
        'store_items',
        sa.Column('slug', sa.String(length=60), nullable=False),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('title', sa.String(length=120), nullable=False),
        sa.Column('description', sa.String(length=255), nullable=False),
        sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('icon', sa.String(length=60), nullable=False),
        sa.Column('sort_order', sa.Integer(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('effect', sa.String(length=30), nullable=True),
        sa.Column('duration_minutes', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('slug'),
    )
    with op.batch_alter_table('store_items', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_store_items_kind'), ['kind'], unique=False)

    op.create_table(
        'user_inventory',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('item_slug', sa.String(length=60), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('is_equipped', sa.Boolean(), nullable=False),
        sa.Column('active_until', sa.DateTime(), nullable=True),
        sa.Column('acquired_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['item_slug'], ['store_items.slug'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'item_slug', name='uq_user_inventory'),
    )
    with op.batch_alter_table('user_inventory', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_user_inventory_user_id'), ['user_id'], unique=False)

    op.create_table(
        'user_hearts',
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('hearts', sa.Integer(), nullable=False),
        sa.Column('max_hearts', sa.Integer(), nullable=False),
        sa.Column('last_refill_at', sa.DateTime(), nullable=False),
        sa.Column('unlimited_until', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id'),
    )

    items = sa.table(
        'store_items',
        sa.column('slug', sa.String),
        sa.column('kind', sa.String),
        sa.column('title', sa.String),
        sa.column('description', sa.String),
        sa.column('price', sa.Integer),
        sa.column('icon', sa.String),
        sa.column('sort_order', sa.Integer),
        sa.column('is_active', sa.Boolean),
        sa.column('effect', sa.String),
        sa.column('duration_minutes', sa.Integer),
    )
    op.bulk_insert(
        items,
        [
            {
                "slug": row[0],
                "kind": row[1],
                "title": row[2],
                "description": row[3],
                "price": row[4],
                "icon": row[5],
                "sort_order": row[6],
                "is_active": True,
                "effect": row[7],
                "duration_minutes": row[8],
            }
            for row in STORE_SEED
        ],
    )


def downgrade():
    with op.batch_alter_table('user_inventory', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_user_inventory_user_id'))

    op.drop_table('user_hearts')
    op.drop_table('user_inventory')

    with op.batch_alter_table('store_items', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_store_items_kind'))

    op.drop_table('store_items')
