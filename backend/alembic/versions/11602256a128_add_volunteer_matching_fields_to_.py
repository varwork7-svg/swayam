"""add_volunteer_matching_fields_to_incidents

Revision ID: 11602256a128
Revises: 7233366def90
Create Date: 2026-10-21 20:25:43.058924

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '11602256a128'
down_revision: Union[str, Sequence[str], None] = '7233366def90'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: Add volunteer matching telemetry and audit fields to incidents table."""
    op.add_column(
        'incidents',
        sa.Column('estimated_volunteers_needed', sa.Integer(), nullable=True),
    )
    op.add_column(
        'incidents',
        sa.Column('dispatched_volunteers_count', sa.Integer(), nullable=True),
    )
    op.add_column(
        'incidents',
        sa.Column('volunteer_matching_status', sa.String(length=50), nullable=True),
    )
    op.add_column(
        'incidents',
        sa.Column('volunteer_matching_metadata', sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema: Drop volunteer matching telemetry and audit fields."""
    op.drop_column('incidents', 'volunteer_matching_metadata')
    op.drop_column('incidents', 'volunteer_matching_status')
    op.drop_column('incidents', 'dispatched_volunteers_count')
    op.drop_column('incidents', 'estimated_volunteers_needed')

