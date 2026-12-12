FROM ghcr.io/astral-sh/uv:0.9.13 AS uv
FROM python:3.12.16-alpine3.25@sha256:bc21b0346f531d55bcf3759f1f03df668fa0f0ba6bb1f5fa50f395f9dd680ea7

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"
WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
ENV UV_HTTP_TIMEOUT=180
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
COPY alembic.ini ./
COPY migrations ./migrations
RUN uv sync --locked --no-dev --no-editable \
    && addgroup -g 10001 meterly \
    && adduser -D -H -u 10001 -G meterly meterly
USER meterly
EXPOSE 8000
CMD ["uvicorn", "meterly.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
