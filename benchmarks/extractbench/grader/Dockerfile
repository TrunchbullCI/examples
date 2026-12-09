# ExtractBench grader for Trunchbull (grader protocol v1, port 8080).
#
# Upstream ExtractBench is vendored unmodified in upstream/ at commit
# db98148b2ce14a719dc36d932116e3e6b5cf9ff6 and installed from its own uv.lock
# (core dependencies only: the evaluator needs no provider SDK). The base
# images are pinned by digest. The network is used only while building; the
# running grader makes no network calls.
#
# The "upstream" stage is also the toolchain tools/prepare.sh runs the
# dataset preparation in, so reference files are rebuilt by the same code.
FROM ghcr.io/astral-sh/uv:0.9.7@sha256:ba4857bf2a068e9bc0e64eed8563b065908a4cd6bfb66b531a9c424c8e25e142 AS uv

FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df AS upstream

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=0 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    HF_HUB_OFFLINE=1 \
    PATH=/opt/venv/bin:$PATH

COPY --from=uv /uv /usr/local/bin/uv

WORKDIR /opt/upstream
COPY upstream/ /opt/upstream/
RUN uv sync --frozen --no-dev --no-editable \
 && rm -rf /root/.cache

FROM upstream

WORKDIR /opt/extractbench
COPY pins.json cases.json server.py /opt/extractbench/
COPY references/ /opt/extractbench/references/

RUN useradd --system --uid 10001 --home-dir /nonexistent grader
USER grader
EXPOSE 8080
CMD ["python", "-I", "/opt/extractbench/server.py"]
