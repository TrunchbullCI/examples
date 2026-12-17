# HumanEval / HumanEval+ grader for Trunchbull (grader protocol v1, port 8080).
#
# EvalPlus is vendored unmodified in upstream/ at
# evalplus/evalplus@26d6d00bb1fd0fa37f39c99d5290da67891d1c5e and imported
# from source. requirements.txt pins, with hashes, the packages its
# evaluate and sanitize modules import, resolved as of that commit's date.
# Python 3.11 matches EvalPlus's own Dockerfile. data/ holds the
# HumanEvalPlus v0.1.10 release file, a protected object
# (tools/prepare.sh fetches and verifies it). The running grader makes no
# network calls.
FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HUMANEVAL_OVERRIDE_PATH=/opt/humaneval/data/HumanEvalPlus-v0.1.10.jsonl.gz \
    XDG_CACHE_HOME=/tmp/cache \
    HF_DATASETS_OFFLINE=1 \
    HF_HUB_OFFLINE=1 \
    TOKENIZERS_PARALLELISM=false

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt \
 && rm /tmp/requirements.txt

WORKDIR /opt/humaneval
COPY upstream/ /opt/humaneval/upstream/
COPY data/ /opt/humaneval/data/
COPY pins.json server.py /opt/humaneval/

RUN useradd --system --uid 10001 --home-dir /nonexistent grader
USER grader
EXPOSE 8080
CMD ["python", "-I", "/opt/humaneval/server.py"]
