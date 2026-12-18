FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c

ARG INSTALL_MINILM=0
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
ENV CLAIMFLOW_STATE_ROOT=/var/lib/claimflow CLAIMFLOW_BIND=0.0.0.0
ENV CLAIMFLOW_MINILM_PATH=/models/minilm
WORKDIR /srv/claimflow

COPY requirements-app.lock requirements-orchestration.lock requirements-retrieval.lock ./
RUN python -m pip install --no-cache-dir --no-deps -r requirements-app.lock \
    && if [ "$INSTALL_MINILM" = "1" ]; then python -m pip install --no-cache-dir -r requirements-retrieval.lock; fi \
    && python -m pip check \
    && groupadd --gid 10001 claimflow \
    && useradd --uid 10001 --gid claimflow --no-create-home claimflow \
    && mkdir -p /var/lib/claimflow \
    && chown claimflow:claimflow /var/lib/claimflow

COPY app ./app
COPY ingest ./ingest
COPY mcp_server ./mcp_server
COPY policies ./policies
COPY synthetic_data ./synthetic_data
COPY web ./web

USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.getenv('CLAIMFLOW_PORT', '8000') + '/ready', timeout=4).close()"]
CMD ["python", "-m", "app.api"]
