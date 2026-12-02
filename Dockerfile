FROM python:3.13.18-bookworm

COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /uvx /bin/

WORKDIR /app

ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy

COPY pyproject.toml uv.lock README.md ./
COPY flight_deals ./flight_deals
RUN uv sync --frozen --no-dev \
    && uv run playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /app/data
VOLUME ["/app/data"]

CMD ["/app/.venv/bin/python", "-m", "flight_deals"]
