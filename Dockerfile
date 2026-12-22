FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml requirements.txt README.md ./
COPY app ./app
COPY analysis ./analysis
COPY core ./core
COPY persistence ./persistence
COPY pipelines ./pipelines
COPY research_agents ./research_agents
COPY services ./services
COPY connectors ./connectors
COPY collection ./collection
COPY governance ./governance
COPY jobs ./jobs
COPY mcp_server ./mcp_server

RUN pip install --no-cache-dir tzdata -e .

# Railway injects $PORT; locally (no PORT) this serves on 8000. docker-compose overrides the command per service.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
