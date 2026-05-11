# Transcript Pool KB

Transcript Pool KB is a content-processing and Agentic RAG workspace for turning
course transcripts into searchable knowledge and validated question-answer
outputs.

The repository contains two related parts:

- A transcript preparation workspace with source transcripts in `data/`,
  generated briefs in `prep-output/`, and helper scripts for preparing or
  publishing content.
- A Python backend that ingests course content, indexes chunks in Qdrant,
  generates grounded questions, validates the results, and exports approved
  questions through an API.

## Core Capabilities

- Ingest transcript and lesson content.
- Normalize, chunk, and attach course/module/lesson metadata.
- Store metadata in Postgres and retrieval vectors in Qdrant.
- Retrieve relevant source context for a generation request.
- Generate structured questions with source references.
- Validate grounding, quality, difficulty, and duplicates.
- Export approved questions as JSON or CSV.
- Run locally with mock model providers, so a GPU is not required for
  development.

## How The System Works

### 1. Offline Indexing

```text
Source files -> Ingestion -> Normalization -> Chunking -> Embeddings -> Storage
```

The indexing flow prepares course material for retrieval. It stores searchable
chunks in Qdrant and keeps job, document, and question-bank metadata in
Postgres.

### 2. Online Question Generation

```text
Request -> Coordinator -> Retrieval -> Context Builder -> Generation -> Validation -> Export
```

The online flow accepts a generation request such as "generate 20 medium
questions from module 3", retrieves grounded evidence, generates structured
questions, validates them, and stores only approved outputs.

## Tech Stack

| Area | Technology |
| --- | --- |
| API | FastAPI |
| Worker queue | Celery + Redis |
| Metadata database | Postgres |
| Vector database | Qdrant |
| ORM and migrations | SQLAlchemy + Alembic |
| Validation and schemas | Pydantic |
| Local provider mode | Mock embedding, reranker, and generation providers |
| Production model path | Qwen through vLLM, BGE-M3 embeddings, BGE reranker |

## Repository Layout

```text
.
|-- src/agentic_rag_question_generation/
|   |-- apps/          # FastAPI app, schemas, worker, and task wiring
|   |-- agent/         # Coordinator and agent workflow pieces
|   |-- core/          # Shared contracts, enums, settings, and interfaces
|   |-- db/            # SQLAlchemy models, repositories, and sessions
|   |-- generation/    # Question generation services and tools
|   |-- infra/         # Provider adapters, factories, health checks, queues
|   |-- ingestion/     # Loaders, normalization, chunking, indexing
|   |-- retrieval/     # Retrieval models, services, and tools
|   |-- validation/    # Validation services and tools
|-- alembic/           # Database migrations
|-- data/              # Source transcript corpus
|-- prep-output/       # Generated briefs, manifests, and handoff files
|-- docs/              # Architecture, product, deployment, and local docs
|-- sample_data/       # Small sample input for local smoke testing
|-- tests/             # Unit and integration tests
```

## Important Scripts

| Script | Purpose |
| --- | --- |
| `build-prep-output.py` | Builds prepared markdown briefs and manifests from transcript folders. |
| `batch-publish.py` | Publishes selected canonical transcript files to a knowledge-base API. |
| `dashboard.py` | Starts a local staging dashboard for checking KB handles and queries. |
| `download_transcripts.py` / `download_recursive.py` | Helper scripts for pulling transcript content into the local workspace. |
| `pitch-coach.py` | Utility script for pitch-related transcript analysis workflows. |

## Local Development

### Prerequisites

- Docker Desktop or Docker Engine with Compose support.
- Python 3.11 or newer if you want to run scripts or tests outside Docker.

### Start The Stack

```powershell
docker compose up --build
```

The default local stack includes:

- API on `http://localhost:8000`
- Postgres
- Qdrant
- Redis
- Celery worker

Check the API health endpoint:

```powershell
curl http://localhost:8000/health
```

The project defaults to `ARGQ_PROVIDER_MODE=mock`, which keeps local development
GPU-free.

## Generate Questions Locally

### Index Sample Content

The Docker image includes `sample_data/lesson.txt` for a quick smoke test.
Index it through the worker:

```powershell
docker compose exec worker celery -A agentic_rag_question_generation.apps.worker:worker_app call agentic_rag_question_generation.workflows.run_indexing_workflow --kwargs "{'request_payload': {'source_path': '/app/sample_data/lesson.txt', 'course_id': 'course-123', 'module_id': 'module-1', 'lesson_id': 'lesson-1', 'document_id': 'doc-lesson-1'}}"
```

### Submit A Generation Job

After content has been indexed, submit a generation job:

```powershell
curl -X POST http://localhost:8000/api/generation/jobs `
  -H "Content-Type: application/json" `
  -d "{\"course_id\":\"course-123\",\"module_id\":\"module-1\",\"lesson_id\":\"lesson-1\",\"question_count\":1,\"question_types\":[\"short_answer\"],\"difficulty\":\"medium\",\"output_format\":\"json\"}"
```

Poll the job:

```powershell
curl http://localhost:8000/api/generation/jobs/<job-id>
```

Fetch approved questions:

```powershell
curl http://localhost:8000/api/generation/jobs/<job-id>/questions
```

Export results:

```powershell
curl http://localhost:8000/api/generation/jobs/<job-id>/export/json
curl http://localhost:8000/api/generation/jobs/<job-id>/export/csv
```

## Prepare Transcript Output

To rebuild the prepared markdown output from the transcript corpus:

```powershell
python build-prep-output.py
```

By default, the script reads from:

```text
C:/transcript-pool-kb/data
```

and writes to:

```text
C:/transcript-pool-kb/prep-output
```

## Configuration

Most local defaults are already defined in `docker-compose.yml`. Optional
overrides can be copied from `.env.example`:

```powershell
Copy-Item .env.example .env
```

Useful environment variables include:

- `API_HOST_PORT`
- `POSTGRES_HOST_PORT`
- `QDRANT_HTTP_HOST_PORT`
- `REDIS_HOST_PORT`
- `ARGQ_PROVIDER_MODE`
- `ARGQ_DATABASE_URL`
- `ARGQ_QDRANT_URL`
- `ARGQ_EXPORT_DIRECTORY`

## Testing

Install development dependencies:

```powershell
python -m pip install -e ".[dev]"
```

Then run:

```powershell
pytest
```

The test suite covers API startup, contracts, ingestion, retrieval, validation,
database repositories, provider health, and worker task behavior.

## More Documentation

- `docs/local_development.md` - Docker Compose startup and local workflow.
- `docs/architecture.md` - System architecture and module responsibilities.
- `docs/product_spec.md` - Product goals, use cases, and expected outputs.
- `docs/production_deployment.md` - Split CPU/GPU deployment guidance.
