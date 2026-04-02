# AGENTS.md

## Project Purpose

Build an **Agentic RAG Question Generation System** for educational content.

The system ingests course materials such as transcripts and PDFs, builds a searchable knowledge base, and generates grounded, structured question-answer outputs through a multi-agent workflow.

This repository must implement the architecture and product requirements defined in:

- `docs/product_spec.md`
- `docs/architecture.md`

If there is any conflict:
1. `docs/product_spec.md` defines **what** the system must do
2. `docs/architecture.md` defines **how** the system should be structured
3. `AGENTS.md` defines **implementation behavior and coding rules**

---

## Primary Goal

Generate high-quality question-answer sets from course content that are:

- grounded in source material
- non-duplicated
- difficulty-controlled
- schema-valid
- exportable
- traceable to source chunks

---

## Required System Shape

The system must have **two major flows**:

### 1. Offline Indexing Flow

Purpose:
- prepare searchable knowledge from source documents

Required stages:
- source intake
- normalization
- segmentation
- chunking
- metadata attachment
- embedding generation
- storage in Qdrant and Postgres

### 2. Online Agentic Generation Flow

Purpose:
- respond to user/admin requests for question generation

Required stages:
- planning
- retrieval
- reranking
- context building
- context critique
- generation
- validation
- export

This repository must **not** collapse the system into a simple one-pass RAG pipeline.

It must preserve the **agentic decision loops** described in the architecture.

---

## Required Agents

The implementation must include these agents as first-class concepts:

### Coordinator Agent
Responsibilities:
- interpret request
- create workflow plan
- route to other agents/tools
- enforce retry limits
- manage workflow state

### Retrieval Agent
Responsibilities:
- rewrite or normalize retrieval queries
- apply metadata filters
- retrieve candidate evidence
- retry retrieval when context is weak

### Context Critic
Responsibilities:
- evaluate retrieved evidence quality
- determine if evidence is sufficient
- request retrieval retry if needed

### Generation Agent
Responsibilities:
- generate structured question-answer objects
- use grounded evidence only
- include source chunk IDs

### Validation Agent
Responsibilities:
- grounding checks
- duplicate detection
- difficulty verification
- quality scoring
- return approve / repair / retry / discard decisions

### Export Agent
Responsibilities:
- persist approved outputs
- prepare API-safe/export-safe representations
- support JSON and CSV export

---

## Required Tools

The implementation must include tools or tool-like components for:

- Embedding Tool
- Retrieval Tool
- Rerank Tool
- Context Builder
- Duplicate Detection Tool
- Export Tool

These tools may be implemented as services/classes/functions, but their responsibilities must remain clearly separated from agent decision logic.

---

## Required Technologies

Use these as the default implementation assumptions unless explicitly overridden:

- Python 3.11
- FastAPI
- Pydantic v2
- SQLAlchemy
- Alembic
- Postgres
- Qdrant
- Celery
- Redis
- vLLM adapter for generation
- BGE-M3 adapter for embeddings
- BGE reranker adapter for reranking
- pytest for tests

The system must support local development with mocks and later swap to real model providers through configuration.

---

## Code Quality Rules

### General
- Use type hints everywhere
- Prefer small, composable modules
- Prefer explicit interfaces/protocols for external dependencies
- Keep business logic separate from infrastructure code
- Avoid giant files
- Avoid hidden side effects
- Keep naming clear and domain-oriented

### Design
- Agents decide
- Tools execute
- Services coordinate
- Repositories persist
- Adapters integrate external systems

### Validation
- Do not allow question persistence before validation passes
- Do not allow generation without retrieved context
- Do not allow direct model calls from random modules; route through adapters/services

### Reliability
- All retry loops must have explicit limits
- All workflow decisions must be traceable through logs or persisted job state
- All generated outputs must be schema-validated before storage

---

## Local Development Rules

The repository must support development without GPU.

That means:

- embedding provider must support a mock implementation
- reranker provider must support a mock implementation
- generation provider must support a mock implementation
- local workflow tests must run without requiring vLLM or GPU hardware

Never hardcode the codebase so that GPU-backed inference is required just to run tests or import modules.

---

## Repository Expectations

The codebase should be organized into clearly separated modules, such as:

```text
apps/
agent/
core/
db/
generation/
ingestion/
infra/
retrieval/
validation/
tests/
docs/
```

Suggested expectations:

- `apps/` for API and worker entrypoints
- `agent/` for agents and orchestration logic
- `core/` for settings, shared schemas, enums, base interfaces
- `db/` for models, repositories, migrations
- `ingestion/` for source parsing, normalization, chunking
- `retrieval/` for retrieval logic, reranking, context building
- `generation/` for generation logic and output schemas
- `validation/` for validation logic and decision policies
- `infra/` for adapters to Qdrant, Postgres, vLLM, embeddings, rerankers
- `tests/` for unit and integration tests

---

## Required Data Contracts

At minimum, the system should define internal schemas/models for:

### TranscriptChunk
Must include fields like:
- `chunk_id`
- `document_id`
- `course_id`
- `module_id`
- `lesson_id`
- `text`
- `position`
- `metadata`

### ContextPackage
Must include fields like:
- `request_id`
- `selected_chunk_ids`
- `context_text`
- `token_count`

### GeneratedQuestion
Must include fields like:
- `question_id`
- `question_type`
- `question`
- `options`
- `answer`
- `explanation`
- `difficulty`
- `source_chunk_ids`
- `quality_score`
- `status`

### ValidationDecision
Must include fields like:
- `question_id`
- `grounded`
- `duplicate`
- `difficulty_match`
- `quality_score`
- `decision`
- `notes`

---

## Required Workflow Behavior

### Offline Indexing
Expected flow:

```text
Source Content
  -> Ingestion Agent
  -> Normalization / Segmentation / Chunking
  -> Embedding Tool
  -> Store in Qdrant + Postgres
```

### Online Agentic Generation
Expected flow:

```text
User/Admin Request
  -> Coordinator Agent
  -> Retrieval Agent
  -> Retrieval Tool
  -> Rerank Tool
  -> Context Builder
  -> Context Critic
      -> if insufficient: retry Retrieval Agent
  -> Generation Agent
  -> Validation Agent
      -> if repairable: retry Generation Agent
      -> if unsupported: retry Retrieval Agent
      -> if invalid: discard
  -> Export Agent
  -> Question Bank / API / Export Output
```

Do not simplify this into:
- retrieve once
- generate once
- store immediately

That would violate the intended system behavior.

---

## Retry Policy

Use explicit retry limits.

Suggested defaults:
- retrieval retries: 3
- generation retries: 2
- repair attempts: 2

These values should be configurable.

The Coordinator Agent should enforce them.

---

## Persistence Rules

Use repositories to hide storage implementation details.

Expected repositories include:
- transcript repository
- document repository
- chunk repository
- job repository
- question repository
- validation repository
- export repository

Agents must not directly manipulate raw database sessions.

---

## Testing Requirements

Every meaningful feature must include tests.

### Minimum required test coverage areas
- transcript parsing
- chunking behavior
- metadata attachment
- repository behavior
- retrieval flow
- reranking integration
- context builder behavior
- context critic decisions
- generation schema validation
- validation decisions
- workflow retry logic
- API startup and basic endpoints

### Testing rules
- prefer unit tests for business logic
- use integration tests for DB/repository behavior
- use mocks for model-backed providers
- avoid tests that depend on live external model services by default

---

## Coding Style Rules

- Use descriptive names
- Prefer composition over inheritance unless inheritance is clearly justified
- Use dataclasses or Pydantic models where appropriate
- Keep agent prompts, configs, and schemas explicit and versionable
- Avoid magic constants; put them in config
- Avoid mixing transport schemas and domain schemas unless intentionally designed

---

## API Rules

If building API endpoints:

- keep request/response models explicit
- validate all external inputs
- return structured errors
- never expose raw internal exceptions directly
- keep generation jobs asynchronous where appropriate

Suggested API areas:
- ingestion endpoints
- generation request endpoints
- job status endpoints
- export endpoints

---

## Configuration Rules

Use configuration-driven design.

All environment-dependent values should come from settings/config, including:

- database URLs
- Qdrant host and collection names
- provider mode (mock vs real)
- model endpoint URLs
- retry limits
- token budgets
- export paths

Do not hardcode deployment-specific values.

---

## Logging and Observability

The system must log enough information to debug workflows.

At minimum capture:
- request IDs
- job IDs
- retrieval queries
- selected chunk IDs
- retry counts
- validation outcomes
- export outcomes
- provider mode
- model version or adapter identity where available

Do not log sensitive raw content unnecessarily, but do preserve enough traceability for debugging.

---

## What Not To Do

Do not:

- turn the architecture into a plain linear RAG pipeline
- skip the Context Critic step
- store unvalidated questions
- let agents directly depend on raw DB or vector store clients
- tightly couple business logic to one model provider
- require GPU for local development
- generate free-form outputs when structured schema is required
- write large untested modules with mixed responsibilities
- hide control flow in prompt text when it belongs in code
- bypass repository or adapter layers for convenience

---

## Preferred Development Order

Implement in this order unless the repo state suggests a better sequencing:

1. repository scaffold
2. core config and shared schemas
3. DB models and repositories
4. ingestion pipeline
5. embedding and vector storage integration
6. retrieval tool and retrieval agent
7. rerank tool and context builder
8. context critic
9. generation agent
10. validation agent
11. coordinator agent
12. export flow
13. API endpoints
14. worker/job orchestration
15. integration tests
16. docker/infra setup

---

## How to Work in This Repo

When asked to implement a feature:

1. read relevant files first
2. respect `docs/product_spec.md`
3. respect `docs/architecture.md`
4. keep changes minimal but complete
5. update or add tests
6. summarize assumptions
7. note follow-up work if needed

When creating new modules:
- keep them import-safe
- avoid circular dependencies
- define explicit interfaces where external systems are involved

When making architectural choices:
- prefer the option that preserves modularity, testability, and agent-tool separation

---

## Expected Outcome

This repository should evolve into a production-friendly backend system that:

- ingests course materials
- builds a searchable knowledge base
- runs an agentic RAG workflow
- generates grounded educational questions
- validates output quality
- stores and exports approved question banks

Every code change should move the repository toward that outcome.