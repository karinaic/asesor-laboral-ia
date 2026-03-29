FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml .
COPY uv.lock* .

RUN pip install uv && \
    uv sync --frozen --no-dev

COPY . .

RUN mkdir -p data/docs data/chroma_db

RUN chmod +x startup.sh

EXPOSE 7860

HEALTHCHECK CMD curl --fail http://localhost:7860/_stcore/health || exit 1

CMD ["./startup.sh"]