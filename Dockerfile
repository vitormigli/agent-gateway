FROM python:3.11-slim

RUN pip install --no-cache-dir uv

WORKDIR /app
COPY pyproject.toml uv.lock* README.md ./
RUN uv sync --no-dev --no-install-project

COPY src ./src
COPY flags ./flags
RUN uv sync --no-dev

# Traffic only goes to healthy instances.
HEALTHCHECK --interval=5s --timeout=3s --start-period=15s --retries=5 \
  CMD uv run --no-sync python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

EXPOSE 8000
CMD ["uv", "run", "--no-sync", "uvicorn", "agent_gateway.api:app", "--host", "0.0.0.0", "--port", "8000"]
