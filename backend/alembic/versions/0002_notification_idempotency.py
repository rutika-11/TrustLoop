"""Add event_type and idempotency_key to notifications for safe deduplication.

Revision ID: 0002_notification_idempotency
Revises: 0001_initial_schema
Create Date: 2026-12-22
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0002_notification_idempotency"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "notifications",
        sa.Column("event_type", sa.String(length=48), nullable=True),
    )
    op.add_column(
        "notifications",
        sa.Column("idempotency_key", sa.String(length=160), nullable=True),
    )
    op.create_unique_constraint(
        "uq_notifications_user_idempotency_key",
        "notifications",
        ["user_id", "idempotency_key"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_notifications_user_idempotency_key",
        "notifications",
        type_="unique",
    )
    op.drop_column("notifications", "idempotency_key")
    op.drop_column("notifications", "event_type")
