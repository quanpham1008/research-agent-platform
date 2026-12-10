FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml requirements.txt README.md ./
COPY app ./app
COPY core ./core
COPY persistence ./persistence
COPY pipelines ./pipelines
COPY research_agents ./research_agents
COPY services ./services
COPY connectors ./connectors
COPY collection ./collection
COPY jobs ./jobs

RUN pip install --no-cache-dir tzdata -e .

CMD ["python", "-m", "jobs.scheduler"]
