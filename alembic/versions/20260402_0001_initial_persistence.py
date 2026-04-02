"""Initial persistence schema."""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "20260402_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "documents",
        sa.Column("document_id", sa.String(length=255), nullable=False),
        sa.Column("course_id", sa.String(length=255), nullable=False),
        sa.Column("module_id", sa.String(length=255), nullable=True),
        sa.Column("lesson_id", sa.String(length=255), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_uri", sa.String(length=1024), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("document_id"),
    )
    op.create_index("ix_documents_course_id", "documents", ["course_id"], unique=False)
    op.create_index("ix_documents_lesson_id", "documents", ["lesson_id"], unique=False)
    op.create_index("ix_documents_module_id", "documents", ["module_id"], unique=False)

    op.create_table(
        "jobs",
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("retrieval_attempts", sa.Integer(), nullable=False),
        sa.Column("generation_attempts", sa.Integer(), nullable=False),
        sa.Column("repair_attempts", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("job_id"),
    )
    op.create_index("ix_jobs_request_id", "jobs", ["request_id"], unique=False)
    op.create_index("ix_jobs_status", "jobs", ["status"], unique=False)

    op.create_table(
        "generated_questions",
        sa.Column("question_id", sa.String(length=36), nullable=False),
        sa.Column("question_type", sa.String(length=32), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("difficulty", sa.String(length=32), nullable=False),
        sa.Column("source_chunk_ids", sa.JSON(), nullable=False),
        sa.Column("course_id", sa.String(length=255), nullable=False),
        sa.Column("module_id", sa.String(length=255), nullable=True),
        sa.Column("lesson_id", sa.String(length=255), nullable=True),
        sa.Column("quality_score", sa.Float(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("question_id"),
    )
    op.create_index(
        "ix_generated_questions_course_id",
        "generated_questions",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        "ix_generated_questions_lesson_id",
        "generated_questions",
        ["lesson_id"],
        unique=False,
    )
    op.create_index(
        "ix_generated_questions_module_id",
        "generated_questions",
        ["module_id"],
        unique=False,
    )
    op.create_index(
        "ix_generated_questions_status",
        "generated_questions",
        ["status"],
        unique=False,
    )
    op.create_index(
        "ix_generated_questions_scope",
        "generated_questions",
        ["course_id", "module_id", "lesson_id"],
        unique=False,
    )

    op.create_table(
        "transcript_chunks",
        sa.Column("chunk_id", sa.String(length=255), nullable=False),
        sa.Column("document_id", sa.String(length=255), nullable=False),
        sa.Column("course_id", sa.String(length=255), nullable=False),
        sa.Column("module_id", sa.String(length=255), nullable=True),
        sa.Column("lesson_id", sa.String(length=255), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=True),
        sa.Column("speaker", sa.String(length=255), nullable=True),
        sa.Column("start_timestamp", sa.Float(), nullable=True),
        sa.Column("end_timestamp", sa.Float(), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.document_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("chunk_id"),
    )
    op.create_index(
        "ix_transcript_chunks_course_id",
        "transcript_chunks",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        "ix_transcript_chunks_document_position",
        "transcript_chunks",
        ["document_id", "position"],
        unique=False,
    )
    op.create_index(
        "ix_transcript_chunks_lesson_id",
        "transcript_chunks",
        ["lesson_id"],
        unique=False,
    )
    op.create_index(
        "ix_transcript_chunks_module_id",
        "transcript_chunks",
        ["module_id"],
        unique=False,
    )
    op.create_index(
        "ix_transcript_chunks_scope",
        "transcript_chunks",
        ["course_id", "module_id", "lesson_id"],
        unique=False,
    )

    op.create_table(
        "exports",
        sa.Column("export_id", sa.String(length=36), nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("output_format", sa.String(length=16), nullable=False),
        sa.Column("location", sa.String(length=1024), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.job_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("export_id"),
    )
    op.create_index("ix_exports_job_id", "exports", ["job_id"], unique=False)

    op.create_table(
        "validation_results",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("question_id", sa.String(length=36), nullable=False),
        sa.Column("grounded", sa.Boolean(), nullable=False),
        sa.Column("duplicate", sa.Boolean(), nullable=False),
        sa.Column("difficulty_match", sa.Boolean(), nullable=False),
        sa.Column("quality_score", sa.Float(), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.JSON(), nullable=False),
        sa.Column("validated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["generated_questions.question_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_validation_results_question_id",
        "validation_results",
        ["question_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_validation_results_question_id", table_name="validation_results")
    op.drop_table("validation_results")
    op.drop_index("ix_exports_job_id", table_name="exports")
    op.drop_table("exports")
    op.drop_index("ix_transcript_chunks_scope", table_name="transcript_chunks")
    op.drop_index("ix_transcript_chunks_module_id", table_name="transcript_chunks")
    op.drop_index("ix_transcript_chunks_lesson_id", table_name="transcript_chunks")
    op.drop_index("ix_transcript_chunks_document_position", table_name="transcript_chunks")
    op.drop_index("ix_transcript_chunks_course_id", table_name="transcript_chunks")
    op.drop_table("transcript_chunks")
    op.drop_index("ix_generated_questions_scope", table_name="generated_questions")
    op.drop_index("ix_generated_questions_status", table_name="generated_questions")
    op.drop_index("ix_generated_questions_module_id", table_name="generated_questions")
    op.drop_index("ix_generated_questions_lesson_id", table_name="generated_questions")
    op.drop_index("ix_generated_questions_course_id", table_name="generated_questions")
    op.drop_table("generated_questions")
    op.drop_index("ix_jobs_status", table_name="jobs")
    op.drop_index("ix_jobs_request_id", table_name="jobs")
    op.drop_table("jobs")
    op.drop_index("ix_documents_module_id", table_name="documents")
    op.drop_index("ix_documents_lesson_id", table_name="documents")
    op.drop_index("ix_documents_course_id", table_name="documents")
    op.drop_table("documents")
