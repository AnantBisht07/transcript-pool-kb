# Production Deployment

## Goal

Run the CPU application services separately from GPU-backed inference services, while keeping the codebase provider-driven and deployable on infrastructure such as Lambda Cloud.

## Split Deployment Model

### CPU App Services

Run these on standard CPU instances or managed services:

- FastAPI API
- Celery worker
- Postgres
- Qdrant
- Redis

These services own orchestration, persistence, retrieval flow control, validation, exports, and API delivery.

### GPU Inference Services

Run these on GPU-capable infrastructure such as Lambda Cloud instances:

- vLLM generation endpoint
- BGE-M3 embedding endpoint
- BGE reranker endpoint

Treat these as external inference adapters. The app only depends on their HTTP endpoints and health URLs.

## Provider Switching

Provider selection is configuration-driven.

- In `development` and `testing`, the app resolves to mock providers unless `ARGQ_PROVIDER_MODE` is explicitly set.
- In `production`, the app resolves to real providers when `ARGQ_PROVIDER_MODE` is not explicitly set.
- You can still force `ARGQ_PROVIDER_MODE=mock` for controlled smoke tests on a production-like stack.

## Required Environment Variables

Use `.env.production.example` as the baseline.

Key production inference variables:

- `ARGQ_GENERATION_PROVIDER_URL`
- `ARGQ_GENERATION_PROVIDER_HEALTH_URL`
- `ARGQ_GENERATION_MODEL_NAME`
- `ARGQ_EMBEDDING_PROVIDER_URL`
- `ARGQ_EMBEDDING_PROVIDER_HEALTH_URL`
- `ARGQ_EMBEDDING_MODEL_NAME`
- `ARGQ_RERANKER_PROVIDER_URL`
- `ARGQ_RERANKER_PROVIDER_HEALTH_URL`
- `ARGQ_RERANKER_MODEL_NAME`
- `ARGQ_PROVIDER_HEALTH_TIMEOUT_SECONDS`

Set the health URLs to endpoints that return a success status when the service is reachable. The app treats HTTP `2xx`, `401`, and `403` as reachable responses for connectivity checks.

## Compose Variant

For a self-managed CPU app stack, use `docker-compose.production.yml`:

```powershell
docker compose -f docker-compose.production.yml --env-file .env.production.example up --build -d
```

This compose file intentionally keeps GPU inference services external. Point the provider URLs at your deployed inference endpoints instead of co-locating model serving inside the app stack.

## Health Checks

### Liveness

- `GET /health`

Returns app liveness plus the resolved provider mode and environment.

### Provider Connectivity

- `GET /health/providers`

Returns structured connectivity status for:

- generation provider
- embedding provider
- reranker provider

In mock mode, provider connectivity probes are skipped and reported as healthy-for-local-use.
In real-provider mode, the endpoint returns HTTP `503` if any configured provider health probe fails.

## Lambda Cloud Guidance

Lambda Cloud should remain an infrastructure concern, not an application dependency.

Recommended pattern:

1. Deploy the GPU inference services on Lambda Cloud.
2. Expose stable internal URLs or load-balanced DNS names for each provider.
3. Deploy the API and worker stack separately on CPU infrastructure.
4. Set the production provider URLs and health URLs through environment variables.
5. Verify `/health` and `/health/providers` before allowing generation traffic.

## Suggested Rollout Sequence

1. Stand up Postgres, Qdrant, and Redis.
2. Deploy GPU inference services and verify their standalone health endpoints.
3. Bring up the API and worker with production environment variables.
4. Run `/health/providers` until all providers report `ok`.
5. Execute one offline indexing job.
6. Execute one online generation job and verify JSON or CSV export.
