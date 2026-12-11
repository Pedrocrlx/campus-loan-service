FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim AS build
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-python-downloads

FROM python:3.14-slim-bookworm AS runtime
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1

## Create an 'loan' group and user (run as non-root user inside of container)
RUN groupadd --gid 10001 loan \
    && useradd --uid 10001 --gid loan --no-create-home loan

COPY --from=build /app/.venv /app/.venv
COPY alembic.ini .
COPY migrations migrations
COPY src/ ./src/
USER loan
EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
