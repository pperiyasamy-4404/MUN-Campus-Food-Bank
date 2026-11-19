"""let go of a held time when nobody is there

Revision ID: c38ab4e9b13d
Revises: a4d7e2c9b513
Create Date: 2026-11-18 22:30:00.000000

Prakash, 18 Nov: like a bank app, a student holding a time who does nothing on
the page for about 3 minutes loses it, so it opens for others. The 10 minutes
still end the hold however busy they are.

settings.idle_minutes: the 3 minutes, which the coordinator can change.
holds.held_at_most_until: the end of the 10 minutes. holds.held_until now moves
on while the student uses the page, but never past it. A hold made before this
keeps its full time: its end is copied across.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'c38ab4e9b13d'
down_revision: str | Sequence[str] | None = 'a4d7e2c9b513'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # 3 for the settings row there already, then no default, like the other settings.
    op.add_column('settings', sa.Column('idle_minutes', sa.Integer(), server_default='3', nullable=False))
    op.alter_column('settings', 'idle_minutes', server_default=None)
    op.create_check_constraint(op.f('ck_settings_idle_minutes_at_least_1'), 'settings', 'idle_minutes >= 1')

    op.add_column('holds', sa.Column('held_at_most_until', sa.DateTime(timezone=True), nullable=True))
    op.execute('UPDATE holds SET held_at_most_until = held_until')
    op.alter_column('holds', 'held_at_most_until', nullable=False)
    op.create_check_constraint(
        op.f('ck_holds_held_within_its_minutes'), 'holds', 'held_until <= held_at_most_until'
    )


def downgrade() -> None:
    """Downgrade schema. A hold keeps the time it has now."""
    op.drop_constraint(op.f('ck_holds_held_within_its_minutes'), 'holds', type_='check')
    op.drop_column('holds', 'held_at_most_until')
    op.drop_constraint(op.f('ck_settings_idle_minutes_at_least_1'), 'settings', type_='check')
    op.drop_column('settings', 'idle_minutes')
