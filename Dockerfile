FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

RUN uv pip install --system fastapi uvicorn pyzk

FROM python:3.12-slim

WORKDIR /app
COPY --from=builder /usr/local /usr/local
COPY app/ app/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

EXPOSE 9876

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "9876"]
