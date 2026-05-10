FROM python:3.12-slim

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY src/ ./src/
COPY main.py .

# Persistent data directory (SQLite db lives here)
RUN mkdir -p /app/data
VOLUME ["/app/data"]

# Reasonable defaults; override via env / docker-compose
ENV PYTHONUNBUFFERED=1 \
    DATABASE_PATH=/app/data/bot.db

CMD ["python", "main.py"]
