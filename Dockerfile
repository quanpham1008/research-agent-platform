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

CMD ["python", "-m", "jobs.scheduler"]
