# Local Development

## Goal

Run the API, worker, Postgres, Qdrant, and Redis locally with mock providers so no GPU or vLLM service is required.

## Prerequisites

- Docker Desktop or Docker Engine with Compose support

## Startup

1. Start the local stack from a fresh clone:

   ```powershell
   docker compose up --build
   ```

   If those default host ports are already in use on your machine, override them inline without
   changing the internal container-to-container wiring:

   ```powershell
   $env:API_HOST_PORT="18000"
   $env:POSTGRES_HOST_PORT="15432"
   $env:QDRANT_HTTP_HOST_PORT="16333"
   $env:REDIS_HOST_PORT="16379"
   docker compose up --build
   ```

2. Verify the rendered Compose config if you want a quick preflight check:

   ```powershell
   docker compose config
   ```

3. Verify the API is healthy:

   ```powershell
   curl http://localhost:8000/health
   ```

   If you changed `API_HOST_PORT`, use that host port in the URL instead.

## Optional Overrides

You can start the stack without creating a `.env` file.

`.env.example` is a reference template for optional overrides. If you want to customize ports,
broker settings, provider mode, or database URLs, copy it to `.env` first:

```powershell
Copy-Item .env.example .env
```

Docker Compose will automatically pick up `.env` overrides when it exists.
The host-port variables are `API_HOST_PORT`, `POSTGRES_HOST_PORT`, `QDRANT_HTTP_HOST_PORT`,
and `REDIS_HOST_PORT`.

## Index Content

There is not yet an indexing API endpoint, so the offline indexing flow is triggered through the worker task.

Example:

```powershell
docker compose exec worker celery -A agentic_rag_question_generation.apps.worker:worker_app call agentic_rag_question_generation.workflows.run_indexing_workflow --kwargs "{'request_payload': {'source_path': '/app/sample_data/lesson.txt', 'course_id': 'course-123', 'module_id': 'module-1', 'lesson_id': 'lesson-1', 'document_id': 'doc-lesson-1'}}"
```

The repository now ships `/app/sample_data/lesson.txt` inside the image for a quick smoke path.
For local iteration beyond that sample, mount or copy source files into the container path you plan to use.

## Submit Generation Jobs

After indexing content, submit a generation request:

```powershell
curl -X POST http://localhost:8000/api/generation/jobs `
  -H "Content-Type: application/json" `
  -d "{\"course_id\":\"course-123\",\"module_id\":\"module-1\",\"lesson_id\":\"lesson-1\",\"question_count\":1,\"question_types\":[\"short_answer\"],\"difficulty\":\"medium\",\"output_format\":\"json\"}"
```

Then poll the job status:

```powershell
curl http://localhost:8000/api/generation/jobs/<job-id>
```

Fetch approved questions:

```powershell
curl http://localhost:8000/api/generation/jobs/<job-id>/questions
```

Export JSON or CSV:

```powershell
curl http://localhost:8000/api/generation/jobs/<job-id>/export/json
curl http://localhost:8000/api/generation/jobs/<job-id>/export/csv
```

## Notes

- `ARGQ_PROVIDER_MODE=mock` keeps generation, embedding, and reranking local and GPU-free.
- Redis is used as the Celery broker/result backend in this local stack.
- Postgres stores job state, approved questions, validation results, and export metadata.
- Qdrant stores retrieval vectors and payload metadata.
- The Compose file carries local defaults directly, so the tracked configuration is runnable
  without a separate environment file.
