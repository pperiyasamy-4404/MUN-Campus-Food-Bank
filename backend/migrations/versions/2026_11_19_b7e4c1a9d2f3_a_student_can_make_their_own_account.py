"""a student can make their own account

Revision ID: b7e4c1a9d2f3
Revises: 3c255ac8638c
Create Date: 2026-11-19 19:30:00

Link2Feed (rule L7, 19 Nov): a student gets their first password by email,
after Link2Feed matches their MUN number and MCP. Nobody at the counter makes
their account, so it has no volunteer: created_by_staff_id may be empty.

Only loosened, nothing dropped: the code on main still works with this database.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'b7e4c1a9d2f3'
down_revision: str | Sequence[str] | None = '3c255ac8638c'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column('students', 'created_by_staff_id', existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    """Downgrade schema. Fails if a student made their own account: those have no volunteer to name."""
    op.alter_column('students', 'created_by_staff_id', existing_type=sa.Integer(), nullable=False)
