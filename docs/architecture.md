# Architecture — Agentic RAG Question Generation System

## Overview

This system generates structured, grounded question-answer outputs from course materials such as transcripts, PDFs, and other educational content.

It uses an **Agentic Retrieval-Augmented Generation (RAG)** architecture with two major flows:

- **Offline indexing flow** for preparing searchable knowledge
- **Online agentic generation flow** for planning, retrieval, reranking, context evaluation, generation, validation, and export

The system is intentionally designed to be:

- modular
- interface-driven
- locally developable without GPU
- deployable later with GPU-backed model services
- agentic during online generation
- deterministic where reliability matters

---

## Architecture Goals

The architecture must support:

- ingestion of educational source content
- metadata-aware chunking and indexing
- retrieval of relevant source evidence
- grounded question generation from retrieved evidence
- context critique and retry loops
- validation and repair loops
- structured storage and export of generated outputs

This is **not** a simple one-pass RAG pipeline.

It is an **agentic orchestration system** where specialized agents can decide whether to proceed, retry retrieval, repair generation, discard bad output, or escalate to another stage.

---

## Core Architectural Principles

### 1. Clear separation of concerns

The system separates:

- agents
- tools
- services
- infrastructure adapters
- repositories
- storage systems

### 2. Interface-first design

All model-dependent and infrastructure-dependent components must be accessed through interfaces so local development can use mocks and production can use real providers.

### 3. Retrieval before generation

The generation model must not generate question-answer outputs without retrieved context.

### 4. Validation is mandatory

All generated outputs must pass grounding, uniqueness, and quality checks before persistence.

### 5. Local-first, GPU-later

The full workflow should run locally with mock providers before switching to GPU-backed inference services.

### 6. Agentic decisions, deterministic execution

Use:

- **agents for decisions**
- **tools for execution**
- **services for coordination**
- **validators for control**

This keeps the system flexible while staying production-friendly.

---

## System Modes

## 1. Offline Indexing Flow

The offline indexing flow prepares a searchable knowledge base from source materials.

This flow is mostly deterministic.

### Supported Input Sources

Supported source types include:

- `.txt`
- `.srt`
- `.pdf`
- `.json`

These represent course transcripts, notes, subtitles, or structured lesson materials.

### Offline Flow Stages

1. Source intake
2. normalization
3. segmentation
4. chunking
5. metadata attachment
6. embedding generation
7. storage in Qdrant and Postgres

### Offline Flow Responsibilities

#### Ingestion Agent

Responsible for:

- reading source files
- cleaning raw text
- removing formatting noise
- splitting by lesson or module boundaries when available
- segmenting by headings, timestamps, or structural markers
- chunking content into retrieval-friendly segments
- attaching metadata

Typical metadata includes:

- `course_id`
- `module_id`
- `lesson_id`
- `source_type`
- `document_id`
- `chunk_id`
- `position`
- `language`
- `speaker`
- `start_timestamp`
- `end_timestamp`

#### Embedding Tool

Responsible for:

- converting chunks into embeddings using **BGE-M3**
- exposing a stable interface for local mocks and production providers

#### Storage Layer

Two storage systems are used.

##### Qdrant

Stores:

- vector embeddings
- payload metadata
- chunk references
- searchable retrieval records

Used for:

- semantic retrieval
- hybrid retrieval
- filtered retrieval by course/module/lesson metadata

##### Postgres

Stores:

- course/module/lesson structure
- document metadata
- transcript metadata
- ingestion jobs
- generation jobs
- question records
- validation results
- audit and workflow state

---

## 2. Online Agentic Generation Flow

The online generation flow begins with a user or admin request such as:

- Generate 20 Q&A from Module 3
- Generate medium-difficulty MCQs from Lesson 2
- Generate mixed-type questions for an entire course

This flow is explicitly **agentic** because the system can:

- plan execution
- choose retrieval strategies
- critique context quality
- retry retrieval
- repair outputs
- retry generation
- discard low-quality outputs

---

## Agentic Flow Summary

```text
User/Admin Request
  -> Coordinator Agent
  -> Retrieval Agent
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

---

## Main Agents

### Coordinator Agent

The Coordinator Agent is the entry point for online generation workflows.

Responsibilities:

- understand the request
- create an execution plan
- choose which agents and tools to call
- track workflow state
- enforce retry and repair limits
- manage final handoff to export

Examples of decisions:

- whether retrieval scope should be lesson-level, module-level, or course-level
- whether the request needs MCQs, short-answer questions, or mixed output
- whether context is sufficient
- whether generation should be retried
- whether output should be approved, repaired, or discarded

The Coordinator Agent should be orchestration-focused and must not contain low-level database or provider logic.

---

### Retrieval Agent

Responsible for retrieving relevant evidence for question generation.

Responsibilities:

- rewrite or normalize retrieval queries
- choose search scope
- apply metadata filters
- call retrieval tools
- inspect candidate evidence quality
- retry retrieval when context is weak

The Retrieval Agent should be aware of task intent, such as:

- factual question generation
- conceptual question generation
- application-oriented questions
- mixed question generation

The Retrieval Agent produces candidate chunks for reranking and context building.

---

### Context Critic

Responsible for evaluating whether the current evidence set is sufficient for grounded generation.

Responsibilities:

- check whether enough evidence exists
- identify missing coverage
- detect redundancy or shallow context
- determine whether retrieval must be retried
- decide whether broader search, narrower filters, or query rewriting is needed

Possible outputs:

- `sufficient`
- `insufficient_needs_broader_retrieval`
- `insufficient_needs_narrower_retrieval`
- `insufficient_needs_query_rewrite`
- `insufficient_needs_more_examples`

This stage is critical because many generation failures are caused by weak retrieval, not weak generation.

---

### Generation Agent

Responsible for generating structured question-answer outputs.

Responsibilities:

- consume the approved context package
- call **Qwen via vLLM**
- generate schema-valid JSON output
- preserve source chunk IDs
- follow requested count, type, and difficulty
- avoid unsupported claims

Expected output properties:

- machine-readable
- grounded in retrieved context
- traceable back to source chunks
- schema-valid

The Generation Agent must not invent content not supported by evidence.

---

### Validation Agent

Responsible for verifying generation quality.

Responsibilities:

- check grounding against retrieved context
- check whether questions are answerable from evidence
- detect duplicates or near-duplicates
- evaluate clarity and ambiguity
- verify requested difficulty level
- score overall quality
- return the next-step decision

Possible actions:

- `approve`
- `repair_generation`
- `retry_generation`
- `retry_retrieval`
- `discard`

The Validation Agent is a mandatory control layer and may combine deterministic checks with model-assisted checks.

---

### Export Agent

Responsible for final persistence and downstream delivery.

Responsibilities:

- save approved outputs
- persist final records into the Question Bank
- prepare API responses
- support export to JSON and CSV
- attach final job metadata and statuses

This component must not perform generation or validation.

---

## Tools

Tools are callable utilities used by agents.

### Embedding Tool

Responsibilities:

- convert normalized chunks into embeddings
- upsert embeddings into the vector store
- support local mock implementations

### Retrieval Tool

Responsibilities:

- query Qdrant
- apply metadata filters
- return candidate chunk sets

### Rerank Tool

Responsibilities:

- rerank retrieved chunks using a **BGE reranker**
- promote highly relevant evidence
- reduce noisy or weakly related chunks

### Context Builder

Responsibilities:

- merge top-ranked chunks
- remove redundant overlap
- trim irrelevant material
- preserve chunk IDs
- enforce token budget limits
- produce a clean prompt-ready evidence package

The Context Builder is a deterministic tool, not a planning agent.

### Duplicate Detection Tool

Responsibilities:

- compare newly generated questions against each other
- compare against existing stored questions if needed
- return similarity flags for validation

### Export Tool

Responsibilities:

- format approved outputs for API, JSON, or CSV delivery

---

## Services

Services implement business workflow and application logic.

Recommended services:

- ingestion service
- chunking service
- retrieval service
- question generation workflow service
- validation service
- export service
- job orchestration service
- audit/logging service

Services should coordinate repositories and adapters, but should not replace agent decisions.

---

## Infrastructure Adapters

Infrastructure adapters isolate external systems from the domain layer.

Recommended adapters:

- Qdrant adapter
- Postgres adapter
- vLLM adapter
- BGE embedding adapter
- BGE reranker adapter
- queue/worker adapter
- file storage adapter

Adapters make it possible to swap mocks and real providers without rewriting domain logic.

---

## Repositories and Persistence

The persistence layer should be abstracted through repositories.

Recommended repositories:

- transcript repository
- chunk repository
- document repository
- job repository
- question repository
- validation repository
- export repository

These repositories must hide storage-specific details from agents and services.

---

## Data Contracts

### 1. Transcript Chunk

A chunk is the smallest searchable unit used in retrieval.

Suggested fields:

- `chunk_id`
- `document_id`
- `course_id`
- `module_id`
- `lesson_id`
- `text`
- `position`
- `language`
- `speaker`
- `start_timestamp`
- `end_timestamp`
- `metadata`

### 2. Context Package

The Context Builder should output a context package.

Suggested fields:

- `request_id`
- `course_id`
- `module_id`
- `lesson_id`
- `retrieval_query`
- `selected_chunk_ids`
- `context_text`
- `token_count`
- `coverage_notes`

### 3. Generated Question Object

Suggested fields:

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

### 4. Validation Decision

Suggested fields:

- `question_id`
- `grounded`
- `duplicate`
- `difficulty_match`
- `quality_score`
- `decision`
- `notes`

---

## Retry and Repair Loops

A key feature of this architecture is that it is not strictly one-pass.

### Retrieval Retry Loop

If the Context Critic determines that the evidence is insufficient:

- the flow returns to the Retrieval Agent
- the query may be rewritten
- scope may be widened or narrowed
- filters may be adjusted
- another candidate evidence set is produced

### Generation Repair Loop

If validation finds that output is partially valid but repairable:

- the flow returns to the Generation Agent
- only the failed items may be regenerated
- or a targeted repair instruction may be issued

### Retrieval Escalation from Validation

If validation determines that output is unsupported because context was weak:

- the flow may return to the Retrieval Agent instead of only retrying generation

All loops must have hard retry limits to avoid infinite cycles.

---

## Recommended Retry Controls

Suggested defaults:

- max retrieval retries: `3`
- max generation retries: `2`
- max repair attempts: `2`

The Coordinator Agent should enforce these limits.

---

## Logical Layering

A clean implementation should separate the system into the following layers.

### 1. Domain Layer

Contains:

- core entities
- enums
- interfaces
- workflow contracts

### 2. Agent Layer

Contains:

- Coordinator Agent
- Retrieval Agent
- Context Critic
- Generation Agent
- Validation Agent
- Export Agent

### 3. Tool Layer

Contains:

- Embedding Tool
- Retrieval Tool
- Rerank Tool
- Context Builder
- Duplicate Detection Tool
- Export Tool

### 4. Service Layer

Contains:

- ingestion service
- indexing service
- workflow orchestration service
- validation service
- export service

### 5. Infrastructure Layer

Contains:

- adapters
- repositories
- DB clients
- queue clients
- file storage clients
- external model clients

---

## End-to-End Data Flow

### Offline Flow

```text
Source Content
  -> Ingestion Agent
  -> Normalization / Segmentation / Chunking
  -> Embedding Tool
  -> Qdrant + Postgres
```

### Online Agentic Flow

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
  -> Question Bank / API / JSON / CSV
```

---

## Deployment Model

The architecture is designed for split deployment.

### CPU / General Application Instance

Recommended responsibilities:

- FastAPI backend
- Coordinator Agent
- Retrieval Agent
- Ingestion Agent
- Context Builder
- Validation logic
- Export logic
- Postgres
- Qdrant
- job queue / workers

### GPU Inference Instance

Recommended responsibilities:

- Qwen via vLLM
- BGE-M3 embedding service
- BGE reranker service

This separation keeps model-serving isolated from application and storage concerns.

---

## Local Development Strategy

The system should be fully developable without GPU by replacing model-backed components with mocks.

### Local Development Providers

Use:

- mock generation provider
- mock embedding provider
- mock reranker provider
- local Qdrant and Postgres, or mocked repositories if needed

This allows:

- API development
- orchestration testing
- database integration testing
- retrieval workflow testing
- validation workflow testing

### Production Providers

Swap mock providers with:

- vLLM-backed generation provider
- BGE-M3 embedding provider
- BGE reranker provider

This swap must happen through interfaces and configuration, not code rewrites.

---

## Observability and Control

The system should record:

- request IDs
- job IDs
- retrieval queries
- selected chunk IDs
- retry counts
- validation decisions
- final export status
- model/provider versions

This is required for debugging, evaluation, and auditability.

---

## Key Design Decisions

### Why agentic instead of plain pipeline RAG?

Because question generation quality benefits from:

- context sufficiency checks
- retrieval retries
- validation-based repair
- planning and routing logic

### Why not make everything an autonomous agent?

Because unconstrained autonomy adds instability.

This architecture uses:

- **agents for decisions**
- **tools for execution**
- **services for workflow**
- **validators for control**

This keeps the system flexible but production-friendly.

### Why separate offline and online flows?

Because indexing and generation have different performance profiles and failure modes and should not be tightly coupled.

---

## Future Extensions

This architecture should be extensible to support:

- summaries
- flashcards
- explanations
- study guides
- multilingual generation
- more advanced difficulty calibration
- human review workflows
- analytics and quality reporting
- curriculum coverage analysis

For that reason, storage and workflow naming should remain generic and not be tightly coupled to a single output type.

---

## Summary

This architecture combines:

- retrieval-backed grounding
- agentic orchestration
- deterministic quality control
- modular infrastructure boundaries

to support reliable generation of educational question content from raw source materials.

It is designed to be:

- robust
- extensible
- testable
- deployment-friendly
- suitable for local-first development and later GPU-backed scaling