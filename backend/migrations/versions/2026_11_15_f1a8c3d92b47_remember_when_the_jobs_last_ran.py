"""remember when the jobs last ran

Revision ID: f1a8c3d92b47
Revises: e3b9c1f47a20
Create Date: 2026-11-15 03:00:00.000000

Review H4a: /api/health says when the jobs script last finished, so an uptime
monitor can raise the alarm if the jobs stop running.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f1a8c3d92b47'
down_revision: Union[str, Sequence[str], None] = 'e3b9c1f47a20'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'jobs_runs',
        sa.Column('id', sa.Integer(), server_default=sa.text('1'), autoincrement=False, nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('problems', sa.Integer(), nullable=False),
        sa.CheckConstraint('id = 1', name=op.f('ck_jobs_runs_only_one_row')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_jobs_runs')),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('jobs_runs')
