FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install uv

COPY pyproject.toml ./
COPY config.production.yaml ./config.yaml

RUN uv pip install --system -e .

COPY . .

RUN mkdir -p logs data models

EXPOSE 8000

CMD ["python", "main.py"]
