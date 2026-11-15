"""food and categories can be deleted

Revision ID: a4d7e2c9b513
Revises: f1a8c3d92b47
Create Date: 2026-11-15 20:00:00.000000

Prakash, 15 Nov: food added by mistake must be deletable. Food that was never
booked or given out is removed for good. Food with history is kept (old bookings
and the weekly totals point to it), marked deleted_at, and is gone from the app.
The name rules now count only food that isn't deleted, so a name can be used again.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a4d7e2c9b513'
down_revision: Union[str, Sequence[str], None] = 'f1a8c3d92b47'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    for table in ('categories', 'items', 'varieties'):
        op.add_column(table, sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(op.f('ck_varieties_deleted_is_hidden'), 'varieties', 'deleted_at IS NULL OR NOT active')

    op.drop_index('uq_categories_name_lower', table_name='categories')
    op.create_index('uq_categories_name_lower', 'categories', [sa.text('lower(name)')], unique=True,
                    postgresql_where=sa.text('deleted_at IS NULL'))
    op.drop_index('uq_items_name_lower', table_name='items')
    op.create_index('uq_items_name_lower', 'items', [sa.text('lower(name)')], unique=True,
                    postgresql_where=sa.text('deleted_at IS NULL'))
    op.drop_index('uq_varieties_item_id_name_lower', table_name='varieties')
    op.create_index('uq_varieties_item_id_name_lower', 'varieties', ['item_id', sa.text('lower(name)')], unique=True,
                    postgresql_where=sa.text('deleted_at IS NULL'))


def downgrade() -> None:
    """Downgrade schema. Fails if a deleted name was used again, as it should."""
    op.drop_index('uq_varieties_item_id_name_lower', table_name='varieties')
    op.create_index('uq_varieties_item_id_name_lower', 'varieties', ['item_id', sa.text('lower(name)')], unique=True)
    op.drop_index('uq_items_name_lower', table_name='items')
    op.create_index('uq_items_name_lower', 'items', [sa.text('lower(name)')], unique=True)
    op.drop_index('uq_categories_name_lower', table_name='categories')
    op.create_index('uq_categories_name_lower', 'categories', [sa.text('lower(name)')], unique=True)
    op.drop_constraint(op.f('ck_varieties_deleted_is_hidden'), 'varieties', type_='check')
    for table in ('varieties', 'items', 'categories'):
        op.drop_column(table, 'deleted_at')
