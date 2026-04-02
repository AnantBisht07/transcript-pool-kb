FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml README.md alembic.ini ./
COPY alembic ./alembic
COPY sample_data ./sample_data
COPY src ./src

RUN pip install --no-cache-dir .

CMD ["python", "-m", "agentic_rag_question_generation.apps.api"]
