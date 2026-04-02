# Product Specification — Agentic RAG Question Generation System

## Objective

Build a backend system that converts course content such as transcripts, PDFs, and related learning materials into a high-quality, structured Question Bank using an Agentic RAG architecture.

The system must generate question-answer pairs that are:

- grounded in source content
- non-duplicated
- difficulty-controlled
- well-structured
- exportable and reusable

---

## Target Users

- EdTech platforms
- Course creators
- Learning platforms
- Internal training teams
- Assessment builders

---

## Primary Use Cases

The system should support requests such as:

- Generate 20 questions from Module 3
- Generate medium-difficulty MCQs from Lesson 2
- Generate mixed-type questions for the entire course
- Generate grounded short-answer questions from a transcript
- Generate validated export-ready question sets for assessments

---

## Inputs

### Source Content

The system must accept course knowledge sources including:

- transcript files: `txt`, `srt`, `json`
- document files: `pdf`
- structured course metadata

### Course Metadata

Each ingested unit should support:

- `course_id`
- `module_id`
- `lesson_id`

### User or Admin Requests

Requests define the generation task, such as:

- scope: course, module, or lesson
- question count
- question type
- difficulty level
- output format

---

## Outputs

The system must generate structured Question Objects and supporting internal objects for generation and validation.

### Primary Output: Question Object

This is the final validated object stored in the Question Bank.

```json
{
  "question_id": "uuid",
  "question_type": "mcq",
  "question": "string",
  "options": ["string"],
  "answer": "string",
  "explanation": "string",
  "difficulty": "easy | medium | hard",
  "source_chunk_ids": ["chunk_id_1", "chunk_id_2"],
  "course_id": "course_123",
  "module_id": "module_03",
  "lesson_id": "lesson_02",
  "quality_score": 0.92,
  "status": "approved | rejected | needs_review",
  "created_at": "2026-04-02T10:00:00Z"
}
```

### Supporting Internal Schema: Generation Request Object

This represents the request sent into the online generation system.

```json
{
  "course_id": "course_123",
  "module_id": "module_03",
  "lesson_id": "lesson_02",
  "question_count": 20,
  "question_types": ["mcq", "short_answer"],
  "difficulty": "medium",
  "output_format": "json"
}
```

### Supporting Internal Schema: Validation Result Object

This represents the Validation Agent decision for a generated question.

```json
{
  "question_id": "uuid",
  "grounded": true,
  "duplicate": false,
  "difficulty_match": true,
  "quality_score": 0.92,
  "decision": "approve | repair | retry | discard",
  "notes": []
}
```

### Output Requirements

Each generated question must include:

- question text
- answer
- explanation
- source chunk references
- difficulty label
- validation status

### Storage Targets

Validated questions must be stored in:

- Question Bank in Postgres

They must also be exportable via:

- API
- JSON
- CSV

---

## System Modes

### 1. Offline Indexing

This mode processes source content into searchable knowledge units.

Includes:

- ingestion
- normalization
- chunking
- metadata attachment
- embedding generation
- storage in Qdrant and Postgres

### 2. Online Agentic Generation

This mode handles user or admin requests to generate questions from indexed content.

Includes:

- planning
- retrieval
- reranking
- context building
- context critique
- generation
- validation
- export

---

## Core Capabilities

### 1. Content Ingestion

The system must:

- clean and normalize source text
- parse transcripts and documents
- split content into logical units such as lessons or sections
- chunk content into manageable retrieval units
- attach course and lesson metadata

### 2. Retrieval System

The system must support:

- semantic retrieval using embeddings
- optional hybrid retrieval using semantic and keyword signals
- filtering by course, module, and lesson
- reranking of retrieved results
- retrieval retries when evidence is weak

### 3. Agentic Orchestration

The online generation workflow must be implemented as a multi-agent system.

Required agents:

#### Coordinator Agent

Responsible for:

- interpreting the request
- creating an execution plan
- routing tasks to other agents
- maintaining workflow state

#### Retrieval Agent

Responsible for:

- rewriting search queries
- applying filters
- retrieving evidence from Qdrant
- retrying retrieval when evidence is insufficient

#### Context Critic

Responsible for:

- evaluating whether retrieved evidence is relevant and sufficient
- requesting another retrieval pass if context quality is weak

#### Generation Agent

Responsible for:

- generating structured question-answer objects from grounded context
- producing schema-compliant outputs
- including source chunk IDs

#### Validation Agent

Responsible for:

- grounding checks
- duplicate detection
- difficulty verification
- quality scoring
- deciding whether to approve, repair, retry, or discard output

#### Export Agent

Responsible for:

- saving approved questions
- exporting JSON or CSV
- making final outputs available through the API

### 4. Question Generation

The system must:

- use an LLM served through vLLM
- generate structured JSON output
- include citations to source chunk IDs
- support multiple question types:
  - MCQ
  - short answer
  - true/false (optional for MVP)

### 5. Validation and Quality Control

The system must verify:

- grounding in retrieved context
- uniqueness
- clarity and relevance
- difficulty alignment
- schema correctness

The validation step must support these outcomes:

- approve
- repair
- retry
- discard

### 6. Storage and Export

The system must:

- store approved questions in the Question Bank
- expose question data through APIs
- support export to JSON and CSV

---

## Recommended Technical Stack

The initial implementation should assume:

- main LLM: Qwen served through vLLM
- embeddings: BGE-M3
- reranker: BGE reranker
- vector database: Qdrant
- metadata and question bank: Postgres
- API layer: FastAPI
- background jobs: Celery
- local development support through mocks and stubs

This stack is a development assumption, not a hard product requirement, but the system design should align to it.

---

## Success Criteria

### Accuracy

- At least 90 percent of generated questions must be grounded in source content

### Uniqueness

- No more than 5 percent of questions may be duplicate or near-duplicate

### Quality

Generated questions must be:

- clear
- unambiguous
- non-trivial
- relevant to the requested scope

### Difficulty Control

- The generated question set must match the requested difficulty mix

### Reliability

- The system must return structured, schema-valid outputs
- Validation must prevent unsupported questions from entering the Question Bank

### Latency

- The system should generate 20 questions within an acceptable time for the deployed infrastructure

---

## Non-Goals for MVP

The initial version will not include:

- a full UI or dashboard
- multi-tenant organization support
- billing or advanced authentication
- real-time streaming generation
- model fine-tuning
- personalized learner adaptation

---

## Key Risks

- poor chunking may reduce retrieval quality
- weak retrieval may cause hallucinated or low-quality questions
- missing validation may allow duplicates
- agent retry loops may increase cost and latency
- bad difficulty calibration may reduce usefulness of generated assessments

---

## Constraints

The system must:

- support local development without GPU using mocks where needed
- support later deployment on GPU-based inference infrastructure
- remain modular and extensible
- support asynchronous job execution
- preserve source traceability through chunk IDs
- separate offline indexing from online generation workflows

---

## High-Level Workflow

### Offline Indexing

```text
Ingest → Normalize → Chunk → Attach Metadata → Embed → Store
```

### Online Agentic Generation

```text
Request → Plan → Retrieve → Rerank → Build Context → Critique Context
        → Retry Retrieval if Needed
        → Generate → Validate
        → Repair / Retry / Discard if Needed
        → Store / Export
```

---

## Future Enhancements

Potential future improvements include:

- adaptive difficulty tuning
- personalized question generation
- human review dashboard
- analytics on question performance
- multi-language support
- model fine-tuning
- curriculum coverage analysis
- learner-specific feedback loops

---

## Summary

This system combines:

- retrieval-augmented generation for grounding
- agent-based orchestration for decision-making
- validation for quality control

to produce reliable, scalable, and high-quality educational questions from raw course content.

The architecture must be explicitly agentic during online generation, while keeping indexing and storage deterministic and modular.