"""Core shared types and configuration."""

from .constants import (
    DEFAULT_CONTEXT_TOKEN_BUDGET,
    DEFAULT_GENERATION_RETRY_LIMIT,
    DEFAULT_REPAIR_RETRY_LIMIT,
    DEFAULT_RETRIEVAL_RETRY_LIMIT,
    SUPPORTED_SOURCE_EXTENSIONS,
)
from .contracts import (
    ContextPackage,
    GeneratedQuestion,
    GenerationRequest,
    JobStatus,
    TranscriptChunk,
    ValidationDecision,
)
from .enums import (
    ContextCritiqueDecision,
    DifficultyLevel,
    Environment,
    JobState,
    OutputFormat,
    ProviderMode,
    QuestionStatus,
    QuestionType,
    SourceContentType,
    ValidationAction,
)
from .settings import Settings, get_settings

__all__ = [
    "ContextCritiqueDecision",
    "ContextPackage",
    "DEFAULT_CONTEXT_TOKEN_BUDGET",
    "DEFAULT_GENERATION_RETRY_LIMIT",
    "DEFAULT_REPAIR_RETRY_LIMIT",
    "DEFAULT_RETRIEVAL_RETRY_LIMIT",
    "DifficultyLevel",
    "Environment",
    "GeneratedQuestion",
    "GenerationRequest",
    "JobState",
    "JobStatus",
    "OutputFormat",
    "ProviderMode",
    "QuestionStatus",
    "QuestionType",
    "Settings",
    "SourceContentType",
    "SUPPORTED_SOURCE_EXTENSIONS",
    "TranscriptChunk",
    "ValidationAction",
    "ValidationDecision",
    "get_settings",
]
