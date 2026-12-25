# syntax=docker/dockerfile:1.7
FROM node:26-bookworm-slim AS web
WORKDIR /build
COPY frontend/ ./
# Avoid persisting node_modules across each build layer on Docker vfs.
RUN --mount=type=secret,id=build_ca,required=false \
    --mount=type=cache,target=/root/.npm \
    set -eu; \
    if [ -f /run/secrets/build_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/build_ca; fi; \
    npm ci; npm run build; rm -rf node_modules

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /app
ARG PRISM_WITH_TRINO=false
COPY backend/requirements-runtime.lock backend/requirements-trino.lock /app/
COPY backend/app ./app
COPY frontend/src/locales ./locales
COPY --from=web /build/dist ./frontend/dist
# Keep installation and non-root setup in one layer. This also bounds vfs CI disk copies.
RUN --mount=type=secret,id=build_ca,required=false \
    --mount=type=cache,target=/root/.cache/pip \
    set -eu; \
    chmod -R a+rX app locales frontend; \
    apt-get update; \
    apt-get install -y --no-install-recommends libgomp1 tdsodbc unixodbc default-jre-headless tzdata chromium fonts-noto-core fonts-noto-cjk; \
    rm -rf /var/lib/apt/lists/*; \
    if [ -f /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi; \
    case "$PRISM_WITH_TRINO" in true) lock=requirements-trino.lock ;; false) lock=requirements-runtime.lock ;; *) exit 2 ;; esac; \
    pip install -r "$lock"; \
    pip check; \
    groupadd --gid 10001 prism; \
    useradd --uid 10001 --gid 10001 --home-dir /scratch --shell /usr/sbin/nologin prism; \
    mkdir -p /scratch/tmp; chown -R 10001:10001 /scratch
ENV HOME=/scratch TMPDIR=/scratch/tmp DATA_VIZ_DATA_DIR=/scratch/data PRISM_STATIC_DIR=/app/frontend/dist
USER 10001:10001
EXPOSE 8000
# API role only; the Helm chart defines its own probes for dispatcher and worker roles.
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD ["python","-c","import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health',timeout=4).status==200 else 1)"]
CMD ["python","-m","app.bootstrap.compute_runtime","api","--host","0.0.0.0","--port","8000"]
