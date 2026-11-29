FROM python:3.12-slim

LABEL org.opencontainers.image.source="https://github.com/builditwithgk/jobdraft"       org.opencontainers.image.description="Paste a job. Get an honest draft in Gmail. You press Send."       org.opencontainers.image.licenses="MIT"

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    JOBDRAFT_HOME=/data \
    JOBDRAFT_HOST=0.0.0.0

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install . && rm -rf /app \
    && useradd --create-home --uid 10001 jobdraft \
    && mkdir -p /data && chown jobdraft:jobdraft /data

USER jobdraft
WORKDIR /data
VOLUME /data
EXPOSE 8420
HEALTHCHECK --interval=60s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8420/health', timeout=4)"

# Listening on 0.0.0.0 always means server mode: a password is required and is
# printed once in `docker logs` on the first start. Publish the port to
# 127.0.0.1 only and reach it through an SSH tunnel.
CMD ["jobdraft", "serve"]
