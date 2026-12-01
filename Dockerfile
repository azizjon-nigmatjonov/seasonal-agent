FROM python:3.14-slim
RUN pip install --no-cache-dir uv && useradd -m app
WORKDIR /app
COPY . .
RUN uv sync --frozen --no-dev && mkdir -p data && chown app data
USER app
ENV PATH=/app/.venv/bin:$PATH
CMD ["seasonal-agent"]
