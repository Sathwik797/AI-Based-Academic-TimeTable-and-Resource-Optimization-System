"""Phase B faculty selection workload limits and timetable scope

Revision ID: 52a81d0ff471
Revises: 570d3d51b938
Create Date: 2026-11-25 19:35:10.760492

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '52a81d0ff471'
down_revision: Union[str, Sequence[str], None] = '570d3d51b938'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema non-destructively (SQLite & PostgreSQL compatible)."""
    with op.batch_alter_table('course_assignments', schema=None) as batch_op:
        batch_op.alter_column(
            'faculty_id',
            existing_type=sa.VARCHAR(length=64),
            nullable=True,
        )

    op.add_column('faculty', sa.Column('max_daily_periods', sa.Integer(), nullable=True))
    op.add_column('faculty', sa.Column('max_weekly_periods', sa.Integer(), nullable=True))
    op.add_column(
        'faculty',
        sa.Column('min_daily_free_periods', sa.Integer(), server_default='1', nullable=False),
    )

    with op.batch_alter_table('timetable_entries', schema=None) as batch_op:
        batch_op.add_column(sa.Column('faculty_id', sa.String(length=64), nullable=True))
        batch_op.create_foreign_key(
            'fk_timetable_entries_faculty_id',
            'faculty',
            ['faculty_id'],
            ['id'],
        )

    # Backfill legacy timetable_entries.faculty_id from course_assignments.faculty_id
    op.execute(
        """
        UPDATE timetable_entries
        SET faculty_id = (
            SELECT course_assignments.faculty_id
            FROM course_assignments
            WHERE course_assignments.id = timetable_entries.assignment_id
        )
        WHERE faculty_id IS NULL
        """
    )

    with op.batch_alter_table('timetables', schema=None) as batch_op:
        batch_op.add_column(sa.Column('academic_year_id', sa.String(length=64), nullable=True))
        batch_op.create_foreign_key(
            'fk_timetables_academic_year_id',
            'academic_years',
            ['academic_year_id'],
            ['id'],
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('timetables', schema=None) as batch_op:
        batch_op.drop_constraint('fk_timetables_academic_year_id', type_='foreignkey')
        batch_op.drop_column('academic_year_id')

    with op.batch_alter_table('timetable_entries', schema=None) as batch_op:
        batch_op.drop_constraint('fk_timetable_entries_faculty_id', type_='foreignkey')
        batch_op.drop_column('faculty_id')

    op.drop_column('faculty', 'min_daily_free_periods')
    op.drop_column('faculty', 'max_weekly_periods')
    op.drop_column('faculty', 'max_daily_periods')

    with op.batch_alter_table('course_assignments', schema=None) as batch_op:
        batch_op.alter_column(
            'faculty_id',
            existing_type=sa.VARCHAR(length=64),
            nullable=False,
        )
