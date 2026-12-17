# syntax=docker/dockerfile:1.7
FROM python:3.12-slim-trixie
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HOME=/tmp
WORKDIR /app
COPY backend/requirements-runtime.lock .
RUN --mount=type=secret,id=build_ca,required=false \
    set -eu; \
    apt-get update; \
    apt-get install -y --no-install-recommends postgresql-client-17 libgomp1 unixodbc ca-certificates tzdata; \
    rm -rf /var/lib/apt/lists/*; \
    if [ -f /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi; \
    pip install --no-cache-dir -r requirements-runtime.lock; \
    groupadd --gid 10001 prism; \
    useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin prism
COPY backend/app ./app
COPY tools/backup_restore.py tools/scheduled_recovery.py ./tools/
RUN chmod -R a+rX /app/app /app/tools
USER 10001:10001
ENTRYPOINT ["python", "-m", "tools.backup_restore"]
