"""Add academic_term_settings table

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-11 21:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b2c3d4e5f6a7'
down_revision: Union[str, Sequence[str], None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'academic_term_settings',
        sa.Column('academic_term', sa.String(length=32), nullable=False),
        sa.Column('working_days_json', sa.Text(), server_default='[0, 1, 2, 3, 4, 5]', nullable=False),
        sa.Column('teaching_periods_per_day', sa.Integer(), server_default='6', nullable=False),
        sa.Column('period_duration_minutes', sa.Integer(), server_default='50', nullable=False),
        sa.Column('college_start_time', sa.String(length=8), server_default='09:50', nullable=False),
        sa.Column('college_end_time', sa.String(length=8), server_default='15:40', nullable=False),
        sa.Column('lunch_after_period', sa.Integer(), server_default='3', nullable=False),
        sa.Column('lunch_duration_minutes', sa.Integer(), server_default='50', nullable=False),
        sa.Column('reserved_activity_periods', sa.Integer(), server_default='6', nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('academic_term'),
    )


def downgrade() -> None:
    op.drop_table('academic_term_settings')
