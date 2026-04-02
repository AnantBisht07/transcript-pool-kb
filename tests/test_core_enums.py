import json

from agentic_rag_question_generation.core.enums import (
    ContextCritiqueDecision,
    DifficultyLevel,
    HealthStatus,
    JobState,
    OutputFormat,
    ProviderKind,
    ProviderMode,
    QuestionType,
    ValidationAction,
)


def test_str_enums_parse_from_values() -> None:
    assert ProviderMode("mock") is ProviderMode.MOCK
    assert ProviderKind("generation") is ProviderKind.GENERATION
    assert HealthStatus("ok") is HealthStatus.OK
    assert (
        ContextCritiqueDecision("insufficient_needs_query_rewrite")
        is ContextCritiqueDecision.NEEDS_QUERY_REWRITE
    )
    assert QuestionType("mcq") is QuestionType.MCQ
    assert DifficultyLevel("medium") is DifficultyLevel.MEDIUM
    assert OutputFormat("json") is OutputFormat.JSON


def test_str_enums_are_json_friendly() -> None:
    payload = {
        "status": JobState.GENERATING,
        "decision": ValidationAction.RETRY_RETRIEVAL,
    }

    assert json.loads(json.dumps(payload)) == {
        "status": "generating",
        "decision": "retry_retrieval",
    }
