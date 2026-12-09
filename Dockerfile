# API + agent + MCP server in one image.
FROM node:22-slim AS mcp
WORKDIR /app/mcp-server
COPY mcp-server/package*.json ./
RUN npm ci
COPY mcp-server/ ./
RUN npm run build && npm prune --omit=dev

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends nodejs && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml ./
COPY agent/ agent/
COPY api/ api/
COPY db/ db/
RUN pip install --no-cache-dir .
COPY --from=mcp /app/mcp-server /app/mcp-server
ENV PYTHONPATH=/app/agent:/app REGISTRY_MCP_SERVER=/app/mcp-server/dist/index.js
EXPOSE 8000
CMD ["uvicorn", "--factory", "api.app:create_app", "--host", "0.0.0.0", "--port", "8000"]
