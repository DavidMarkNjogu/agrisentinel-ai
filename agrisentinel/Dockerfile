FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10001 app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY agrisentinel ./agrisentinel
COPY web ./web
COPY pitch-deck ./pitch-deck
USER app
EXPOSE 8000
CMD ["sh", "-c", "uvicorn agrisentinel.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
