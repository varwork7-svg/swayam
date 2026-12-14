"""add_ai_severity_and_operational_priority_to_incidents

Revision ID: 7233366def90
Revises: d297462fd1e4
Create Date: 2026-10-21 18:35:46.198081

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '7233366def90'
down_revision: Union[str, Sequence[str], None] = 'd297462fd1e4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: Add operational_priority and advisory AI severity fields to incidents table."""
    # Reuses existing PostgreSQL incident_severity_enum without attempting duplicate creation
    severity_enum = sa.Enum(
        'LOW', 'MEDIUM', 'HIGH', 'CRITICAL',
        name='incident_severity_enum',
        create_type=False,
    )

    # 1. Add operational_priority (nullable first, backfill from severity, then set NOT NULL)
    op.add_column(
        'incidents',
        sa.Column('operational_priority', severity_enum, nullable=True),
    )
    op.execute("UPDATE incidents SET operational_priority = severity WHERE operational_priority IS NULL")
    op.alter_column(
        'incidents',
        'operational_priority',
        nullable=False,
        server_default='MEDIUM',
    )
    op.create_index(
        op.f('ix_incidents_operational_priority'),
        'incidents',
        ['operational_priority'],
        unique=False,
    )

    # 2. Add Advisory AI Severity fields (All nullable to preserve backwards compatibility)
    op.add_column(
        'incidents',
        sa.Column('ai_suggested_severity', severity_enum, nullable=True),
    )
    op.create_index(
        op.f('ix_incidents_ai_suggested_severity'),
        'incidents',
        ['ai_suggested_severity'],
        unique=False,
    )
    op.add_column(
        'incidents',
        sa.Column('ai_severity_confidence', sa.Float(), nullable=True),
    )
    op.add_column(
        'incidents',
        sa.Column('ai_severity_reasoning', sa.Text(), nullable=True),
    )
    op.add_column(
        'incidents',
        sa.Column('ai_severity_factors', sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=True),
    )
    op.add_column(
        'incidents',
        sa.Column('ai_severity_status', sa.String(length=50), nullable=True),
    )
    op.add_column(
        'incidents',
        sa.Column('ai_severity_processed_at', sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema: Drop AI severity fields and operational_priority."""
    op.drop_index(op.f('ix_incidents_ai_suggested_severity'), table_name='incidents')
    op.drop_index(op.f('ix_incidents_operational_priority'), table_name='incidents')

    op.drop_column('incidents', 'ai_severity_processed_at')
    op.drop_column('incidents', 'ai_severity_status')
    op.drop_column('incidents', 'ai_severity_factors')
    op.drop_column('incidents', 'ai_severity_reasoning')
    op.drop_column('incidents', 'ai_severity_confidence')
    op.drop_column('incidents', 'ai_suggested_severity')
    op.drop_column('incidents', 'operational_priority')
