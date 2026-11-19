"""say where a visit is with Link2Feed

Revision ID: c9d1e5f7a3b2
Revises: b7e4c1a9d2f3
Create Date: 2026-11-19 22:30:00

Link2Feed (rules L13, L14, 19 Nov). bookings.link2feed_visit:
- empty: not through Link2Feed (a bag from before it, or the demo's own set-up);
- 'saved': handed over with both cards checked, and the visit saved in Link2Feed.
  It can't be fixed back to a no-show;
- 'waiting': fixed to picked up after the day, with no MCP to hand. It's saved
  in Link2Feed the next time the student types their MCP.

Only added, nothing dropped: the code on main still works with this database.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'c9d1e5f7a3b2'
down_revision: str | Sequence[str] | None = 'b7e4c1a9d2f3'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('bookings', sa.Column('link2feed_visit', sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f('ck_bookings_link2feed_visit_is_known'), 'bookings', "link2feed_visit IN ('saved', 'waiting')"
    )
    op.create_check_constraint(
        op.f('ck_bookings_link2feed_visit_only_when_picked_up'), 'bookings', "link2feed_visit IS NULL OR status = 'picked_up'"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f('ck_bookings_link2feed_visit_only_when_picked_up'), 'bookings', type_='check')
    op.drop_constraint(op.f('ck_bookings_link2feed_visit_is_known'), 'bookings', type_='check')
    op.drop_column('bookings', 'link2feed_visit')
