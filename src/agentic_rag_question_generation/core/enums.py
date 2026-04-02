"""Core enums for workflow configuration and decisions."""

from enum import StrEnum


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TESTING = "testing"
    PRODUCTION = "production"


class ProviderMode(StrEnum):
    MOCK = "mock"
    REAL = "real"


class ProviderKind(StrEnum):
    GENERATION = "generation"
    EMBEDDING = "embedding"
    RERANKER = "reranker"


class HealthStatus(StrEnum):
    OK = "ok"
    DEGRADED = "degraded"
    SKIPPED = "skipped"


class SourceContentType(StrEnum):
    TXT = "txt"
    SRT = "srt"
    JSON = "json"
    PDF = "pdf"


class QuestionType(StrEnum):
    MCQ = "mcq"
    SHORT_ANSWER = "short_answer"
    TRUE_FALSE = "true_false"


class DifficultyLevel(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class OutputFormat(StrEnum):
    JSON = "json"
    CSV = "csv"


class ExportStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


class ContextCritiqueDecision(StrEnum):
    SUFFICIENT = "sufficient"
    NEEDS_BROADER_RETRIEVAL = "insufficient_needs_broader_retrieval"
    NEEDS_NARROWER_RETRIEVAL = "insufficient_needs_narrower_retrieval"
    NEEDS_QUERY_REWRITE = "insufficient_needs_query_rewrite"
    NEEDS_MORE_EXAMPLES = "insufficient_needs_more_examples"


class ValidationAction(StrEnum):
    APPROVE = "approve"
    REPAIR_GENERATION = "repair_generation"
    RETRY_GENERATION = "retry_generation"
    RETRY_RETRIEVAL = "retry_retrieval"
    DISCARD = "discard"


class QuestionStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_REVIEW = "needs_review"


class JobState(StrEnum):
    PENDING = "pending"
    PLANNING = "planning"
    RETRIEVING = "retrieving"
    GENERATING = "generating"
    VALIDATING = "validating"
    EXPORTING = "exporting"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
