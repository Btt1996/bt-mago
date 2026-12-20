# Build from the REPOSITORY ROOT so the API image contains the same corpus
# gate/lexicon as local development (no copied or divergent lexicon):
#   docker build -f apps/api/Dockerfile .
# One uvicorn worker, one replica: SQLite WAL on one volume is the store.
# $PORT is honoured (default 8000). The bind is :: with IPV6_V6ONLY cleared
# (app/serve.py): plain `uvicorn --host ::` is IPv6-only in Python, which
# would break IPv4 compose DNS and healthchecks, while IPv4 alone may break
# Railway private networking.
#
# Root user, deliberately, for this proof: Railway volumes are root-mounted
# and a non-root image writing to one is unproven here (Railway's own
# workaround is running as UID 0 anyway). Do not "harden" this to non-root
# without a live volume write test. No VOLUME declaration either: Railway
# mounts the real volume at /app/data, and a Docker VOLUME would only add a
# misleading anonymous volume elsewhere.
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY apps/api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY apps/api/app ./app
COPY apps/api/scripts ./scripts
COPY corpus/attestation_gate.py corpus/attested_lexicon.json corpus/knowledge_base.jsonl ./corpus/
COPY corpus/data/seed_examples.jsonl ./corpus/data/
COPY corpus/collection/conjugation/tables.jsonl ./corpus/collection/conjugation/
ENV MAGO_CORPUS_DIR=/app/corpus
ENV MAGO_DB_PATH=/app/data/mago.sqlite3
RUN mkdir -p /app/data
EXPOSE 8000
CMD ["python", "-m", "app.serve"]
