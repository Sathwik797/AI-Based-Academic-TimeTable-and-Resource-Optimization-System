"""Roadmap P0.1, CP-1, P2, P3, P6 additive schema extensions

Revision ID: a1b2c3d4e5f6
Revises: 52a81d0ff471
Create Date: 2026-12-10 19:45:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "52a81d0ff471"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "curricula",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("department_id", sa.String(length=64), sa.ForeignKey("departments.id"), nullable=False),
        sa.Column("regulation", sa.String(length=32), nullable=False),
        sa.Column("year_number", sa.Integer(), nullable=False),
        sa.Column("semester", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("archived_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("department_id", "regulation", "year_number", "semester", name="uq_curriculum_dept_reg_yr_sem"),
    )

    op.create_table(
        "curriculum_subjects",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("curriculum_id", sa.String(length=64), sa.ForeignKey("curricula.id", ondelete="CASCADE"), nullable=False),
        sa.Column("subject_id", sa.String(length=64), sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("default_weekly_periods", sa.Integer(), nullable=False),
        sa.Column("default_block_size", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("applies_to_all_batches", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("default_requires_faculty", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.UniqueConstraint("curriculum_id", "subject_id", name="uq_curriculum_subject"),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("email", sa.String(length=128), nullable=False, unique=True),
        sa.Column("full_name", sa.String(length=128), nullable=False),
        sa.Column("hashed_password", sa.String(length=256), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False, server_default="FACULTY"),
        sa.Column("faculty_id", sa.String(length=64), sa.ForeignKey("faculty.id"), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

    op.add_column("academic_years", sa.Column("regulation", sa.String(length=32), nullable=True))

    op.add_column("course_assignments", sa.Column("curriculum_subject_id", sa.String(length=64), nullable=True))
    op.add_column("course_assignments", sa.Column("overridden_fields_json", sa.Text(), nullable=False, server_default="[]"))
    op.add_column("course_assignments", sa.Column("applied_curriculum_revision", sa.Integer(), nullable=True))
    op.add_column("course_assignments", sa.Column("co_faculty_ids_json", sa.Text(), nullable=False, server_default="[]"))
    op.add_column("course_assignments", sa.Column("requires_faculty", sa.Boolean(), nullable=False, server_default=sa.true()))

    op.add_column("optimization_runs", sa.Column("allocate_lab_rooms", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("optimization_runs", sa.Column("generation_mode", sa.String(length=32), nullable=False, server_default="joint"))

    op.add_column("timetables", sa.Column("section_id", sa.String(length=64), nullable=True))

    op.add_column("timetable_entries", sa.Column("session_id", sa.String(length=128), nullable=True))
    op.add_column("timetable_entries", sa.Column("faculty_ids_json", sa.Text(), nullable=False, server_default="[]"))
    op.add_column("timetable_entries", sa.Column("snapshot_json", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("timetable_entries") as batch_op:
        batch_op.drop_column("snapshot_json")
        batch_op.drop_column("faculty_ids_json")
        batch_op.drop_column("session_id")

    with op.batch_alter_table("timetables") as batch_op:
        batch_op.drop_column("section_id")

    with op.batch_alter_table("optimization_runs") as batch_op:
        batch_op.drop_column("generation_mode")
        batch_op.drop_column("allocate_lab_rooms")

    with op.batch_alter_table("course_assignments") as batch_op:
        batch_op.drop_column("requires_faculty")
        batch_op.drop_column("co_faculty_ids_json")
        batch_op.drop_column("applied_curriculum_revision")
        batch_op.drop_column("overridden_fields_json")
        batch_op.drop_column("curriculum_subject_id")

    op.drop_column("academic_years", "regulation")
    op.drop_table("users")
    op.drop_table("curriculum_subjects")
    op.drop_table("curricula")
