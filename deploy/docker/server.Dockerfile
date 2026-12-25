# 3.12, because Python 3.13 refuses certificates of older company CAs that everything else accepts
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv==0.9.* && useradd -u 10001 -m batonworks
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY server ./server
COPY skill ./skill
ENV PYTHONPATH=/app/server BATONWORKS_SKILL_DIR=/app/skill/batonworks-tickets PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1
USER 10001
EXPOSE 8080
CMD ["uvicorn", "batonworks_server.main:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers"]
