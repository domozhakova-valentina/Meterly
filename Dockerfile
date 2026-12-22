FROM ghcr.io/astral-sh/uv:0.9.13 AS uv
FROM python:3.12.16-alpine3.25@sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc

# Alpine security patches published after the Python base image was built.
RUN apk add --no-cache --upgrade \
    busybox=1.38.0-r13 \
    busybox-binsh=1.38.0-r13 \
    ssl_client=1.38.0-r13 \
    krb5-libs=1.22.5-r0 \
    sqlite-libs=3.54.1-r1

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
