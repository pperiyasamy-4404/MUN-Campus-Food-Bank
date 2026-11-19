"""missed pickups pause online booking

Revision ID: 3c255ac8638c
Revises: c38ab4e9b13d
Create Date: 2026-11-18 22:44:50.615236

The president's ask, decided 18 Nov: 3 missed pickups in the last 12 months
pause online booking. Walk-ins still work. A volunteer can turn it back on.

missed_pickups: only the date of each miss, deleted a year after it.
settings.no_show_limit (3, 0 turns it off) and settings.no_show_window_days (365).

No-shows from before this aren't copied in: nobody was told then that they'd count.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '3c255ac8638c'
down_revision: str | Sequence[str] | None = 'c38ab4e9b13d'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('missed_pickups',
    sa.Column('id', sa.Integer(), sa.Identity(always=False), nullable=False),
    sa.Column('student_id', sa.Integer(), nullable=False),
    sa.Column('booking_id', sa.Integer(), nullable=True),
    sa.Column('missed_on', sa.Date(), nullable=False),
    sa.Column('excused_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('forgiven_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['booking_id'], ['bookings.id'], name=op.f('fk_missed_pickups_booking_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['student_id'], ['students.id'], name=op.f('fk_missed_pickups_student_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_missed_pickups')),
    sa.UniqueConstraint('booking_id', name=op.f('uq_missed_pickups_booking_id'))
    )
    op.create_index(op.f('ix_missed_pickups_student_id'), 'missed_pickups', ['student_id'], unique=False)

    # 3 and 365 for the settings row there already, then no default, like the other settings.
    op.add_column('settings', sa.Column('no_show_limit', sa.Integer(), server_default='3', nullable=False))
    op.add_column('settings', sa.Column('no_show_window_days', sa.Integer(), server_default='365', nullable=False))
    op.alter_column('settings', 'no_show_limit', server_default=None)
    op.alter_column('settings', 'no_show_window_days', server_default=None)
    op.create_check_constraint(op.f('ck_settings_no_show_limit_not_negative'), 'settings', 'no_show_limit >= 0')
    op.create_check_constraint(
        op.f('ck_settings_no_show_window_days_at_least_1'), 'settings', 'no_show_window_days >= 1'
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f('ck_settings_no_show_window_days_at_least_1'), 'settings', type_='check')
    op.drop_constraint(op.f('ck_settings_no_show_limit_not_negative'), 'settings', type_='check')
    op.drop_column('settings', 'no_show_window_days')
    op.drop_column('settings', 'no_show_limit')
    op.drop_index(op.f('ix_missed_pickups_student_id'), table_name='missed_pickups')
    op.drop_table('missed_pickups')
