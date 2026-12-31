FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr libgomp1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY agents.py documents.py sample.py app.py writer.py parts.csv ./
COPY web web
RUN python sample.py
USER 10001
CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0"]
