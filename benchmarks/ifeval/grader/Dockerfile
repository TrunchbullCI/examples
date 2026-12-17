# IFEval grader for Trunchbull (grader protocol v1, port 8080).
#
# Upstream instruction_following_eval is vendored unmodified in upstream/ at
# google-research/google-research@e6890f85757dd84e27ca6df2dd30651dafad28e0.
# Its dependencies are installed from requirements.txt with pinned hashes.
# nltk stays on 3.8.1 because upstream loads the punkt sentence tokenizer
# from english.pickle, which nltk 3.9 no longer reads; the punkt data is
# fetched by digest while building. The running grader makes no network
# calls.
FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=0 \
    NLTK_DATA=/opt/nltk_data

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt \
 && rm /tmp/requirements.txt

ADD --checksum=sha256:51c3078994aeaf650bfc8e028be4fb42b4a0d177d41c012b6a983979653660ec \
    https://raw.githubusercontent.com/nltk/nltk_data/1d3c34b4cfd6059986bf4bc604e5929335ab92ff/packages/tokenizers/punkt.zip \
    /tmp/punkt.zip
RUN python -I -c "import zipfile; zipfile.ZipFile('/tmp/punkt.zip').extractall('/opt/nltk_data/tokenizers')" \
 && rm /tmp/punkt.zip

WORKDIR /opt/ifeval
COPY upstream/ /opt/ifeval/upstream/
COPY pins.json server.py /opt/ifeval/

RUN useradd --system --uid 10001 --home-dir /nonexistent grader
USER grader
EXPOSE 8080
CMD ["python", "-I", "/opt/ifeval/server.py"]
