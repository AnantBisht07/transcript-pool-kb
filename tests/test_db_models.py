from sqlalchemy import inspect


def test_model_creation_creates_expected_tables(db_session_manager) -> None:
    inspector = inspect(db_session_manager.engine)

    assert set(inspector.get_table_names()) == {
        "documents",
        "exports",
        "generated_questions",
        "jobs",
        "transcript_chunks",
        "validation_results",
    }

