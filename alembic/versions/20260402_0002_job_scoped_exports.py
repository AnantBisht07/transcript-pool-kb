"""Add job linkage for approved questions and export status metadata."""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "20260402_0002"
down_revision = "20260402_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "generated_questions",
        sa.Column("job_id", sa.String(length=36), nullable=True),
    )
    op.create_index(
        "ix_generated_questions_job_id",
        "generated_questions",
        ["job_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_generated_questions_job_id_jobs",
        "generated_questions",
        "jobs",
        ["job_id"],
        ["job_id"],
        ondelete="SET NULL",
    )

    op.add_column(
        "exports",
        sa.Column(
            "status",
            sa.String(length=16),
            nullable=False,
            server_default="completed",
        ),
    )
    op.add_column(
        "exports",
        sa.Column(
            "question_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.alter_column("exports", "status", server_default=None)
    op.alter_column("exports", "question_count", server_default=None)


def downgrade() -> None:
    op.drop_column("exports", "question_count")
    op.drop_column("exports", "status")
    op.drop_constraint(
        "fk_generated_questions_job_id_jobs",
        "generated_questions",
        type_="foreignkey",
    )
    op.drop_index("ix_generated_questions_job_id", table_name="generated_questions")
    op.drop_column("generated_questions", "job_id")
