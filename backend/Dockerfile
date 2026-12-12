FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-por \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
RUN mkdir -p storage/uploads
# Render gratuito = 512 MB de RAM: 1 worker só (cada worker duplicaria o
# processo inteiro) e menos arenas do malloc (fragmentação segura RAM).
ENV MALLOC_ARENA_MAX=2 PYTHONUNBUFFERED=1
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
