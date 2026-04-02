import importlib

import pytest

MODULES = [
    "agentic_rag_question_generation",
    "agentic_rag_question_generation.apps.api",
    "agentic_rag_question_generation.apps.dependencies",
    "agentic_rag_question_generation.apps.schemas",
    "agentic_rag_question_generation.apps.tasks",
    "agentic_rag_question_generation.apps.worker",
    "agentic_rag_question_generation.agent.coordinator",
    "agentic_rag_question_generation.agent.retrieval",
    "agentic_rag_question_generation.agent.context_critic",
    "agentic_rag_question_generation.agent.generation",
    "agentic_rag_question_generation.agent.ingestion",
    "agentic_rag_question_generation.agent.validation",
    "agentic_rag_question_generation.agent.export",
    "agentic_rag_question_generation.core.constants",
    "agentic_rag_question_generation.core.contracts",
    "agentic_rag_question_generation.core.interfaces",
    "agentic_rag_question_generation.core.settings",
    "agentic_rag_question_generation.db.models",
    "agentic_rag_question_generation.db.repositories",
    "agentic_rag_question_generation.db.session",
    "agentic_rag_question_generation.ingestion.chunking",
    "agentic_rag_question_generation.ingestion.indexing_service",
    "agentic_rag_question_generation.ingestion.loaders",
    "agentic_rag_question_generation.ingestion.models",
    "agentic_rag_question_generation.ingestion.normalization",
    "agentic_rag_question_generation.ingestion.segmentation",
    "agentic_rag_question_generation.ingestion.service",
    "agentic_rag_question_generation.retrieval.models",
    "agentic_rag_question_generation.retrieval.service",
    "agentic_rag_question_generation.retrieval.tools",
    "agentic_rag_question_generation.generation.service",
    "agentic_rag_question_generation.generation.tools",
    "agentic_rag_question_generation.generation.workflow_service",
    "agentic_rag_question_generation.validation.service",
    "agentic_rag_question_generation.validation.tools",
    "agentic_rag_question_generation.infra.adapters",
    "agentic_rag_question_generation.infra.factories",
    "agentic_rag_question_generation.infra.health",
    "agentic_rag_question_generation.infra.task_queue",
]


@pytest.mark.parametrize("module_name", MODULES)
def test_module_imports(module_name: str) -> None:
    assert importlib.import_module(module_name) is not None
