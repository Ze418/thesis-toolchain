FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 gcc clang valgrind ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY original/ /app/original/
COPY source-manifest.json /app/source-manifest.json
COPY tests/ /app/tests/
COPY scripts/run_checks.py /app/scripts/run_checks.py
CMD ["python3", "scripts/run_checks.py", "--integration", "--output", "/app/results"]
