# Stage 1: install the packages. This layer is rebuilt only when the lock file changes.
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS build
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Stage 2: the small final image, without build tools.
FROM python:3.13-slim-bookworm
WORKDIR /srv
RUN useradd --create-home app
COPY --from=build /srv/.venv .venv
COPY --chown=app . .
RUN chown app /srv /srv/data
USER app
ENV PATH="/srv/.venv/bin:$PATH" PYTHONUNBUFFERED=1
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["sh", "-c", "python data/seed.py && python -m app.ingest && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
