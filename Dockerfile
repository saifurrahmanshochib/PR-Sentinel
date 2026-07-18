# M2 image — runs the GitHub App webhook server.
# The M1 analysis engine works standalone via the `pr-sentinel` CLI without this.
FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --upgrade pip && pip install ".[server]"

EXPOSE 8000

# Webhook server entrypoint (implemented in M2).
CMD ["uvicorn", "pr_sentinel.server.main:app", "--host", "0.0.0.0", "--port", "8000"]
