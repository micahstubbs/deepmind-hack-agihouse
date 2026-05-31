FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml /app/
COPY cellforge /app/cellforge
COPY fixtures /app/fixtures

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -e ".[web]"

EXPOSE 8000

CMD ["uvicorn", "cellforge.web:app", "--host", "0.0.0.0", "--port", "8000"]
