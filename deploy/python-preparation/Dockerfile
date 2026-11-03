# syntax=docker/dockerfile:1.7
FROM python:3.12-slim-bookworm
RUN --mount=type=secret,id=build_ca,required=false \
    if [ -f /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi; \
    pip install --no-cache-dir polars==1.44.2 pandas==2.3.3 pyarrow==24.0.0
COPY --chmod=0444 runner.py /runner/runner.py
RUN chmod 0555 /runner
ENV POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
ENTRYPOINT ["python", "-I", "/runner/runner.py"]
