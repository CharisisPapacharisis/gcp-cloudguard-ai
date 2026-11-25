
FROM python:3.13-slim

WORKDIR /app

# Install uv.
RUN pip install --no-cache-dir uv

# Install dependencies from the lockfile.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Copy application and synthetic data.
COPY app/ ./app/
COPY data/documents/ ./data/documents/

# Run as a non-root user.
RUN useradd --create-home appuser \
    && chown -R appuser:appuser /app

USER appuser

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1
ENV APP_ENV=cloud

EXPOSE 8080

CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
