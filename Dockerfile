FROM python:3.12-slim

WORKDIR /app

# Dependencies first (better layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App code + pre-computed model artifacts + squad data
COPY backend/ ./backend/
COPY frontend/ ./frontend/
COPY artifacts/ ./artifacts/
COPY data/ ./data/

EXPOSE 8000
# $PORT is provided by the host (Render/Railway); defaults to 8000 locally.
CMD ["sh", "-c", "uvicorn backend.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
