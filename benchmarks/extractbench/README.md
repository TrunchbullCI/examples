# ExtractBench Trunchbull port

An unofficial port of [ExtractBench](https://github.com/run-llama/ExtractBench)
(LlamaIndex, Apache-2.0) for Trunchbull. It is not maintained by or affiliated
with LlamaIndex and does not replace the upstream project. Cite it and report
dataset issues upstream:
[paper](https://arxiv.org/abs/2607.29677),
[dataset](https://huggingface.co/datasets/llamaindex/ExtractBench),
[leaderboard](https://www.extractbench.ai/).

Each case attaches one enterprise PDF and gives its JSON Schema. The model
returns one JSON object, and the grader scores it with upstream ExtractBench's
own Python evaluator, unmodified.

| Pin           | Value                                                                                      |
| ------------- | ------------------------------------------------------------------------------------------ |
| Upstream code | `run-llama/ExtractBench` @ `db98148b2ce14a719dc36d932116e3e6b5cf9ff6` (1.0.0)              |
| Dataset       | `llamaindex/ExtractBench` @ `cf8568882e56774bc550a58e054d88620176eb27`                     |
| Scorer        | `ExtractEvaluator` at the upstream commit above (includes the Dec 8, 2026 scoring changes) |
| Prompt        | Upstream `DEFAULT_SYSTEM_PROMPT` / `DEFAULT_USER_INSTRUCTION`, schema appended             |
| Cases         | 325 of 370 documents (short 230, medium 82, long 13)                                       |

Exact hashes for every generated and vendored file are in
[`provenance.json`](./provenance.json).

## Task and prompt

Upstream's direct-model pipelines (`*_extract_oneshot_structured_output_file`)
send `DEFAULT_SYSTEM_PROMPT` as the system message and the document with
`DEFAULT_USER_INSTRUCTION` as the user message, and pass the schema as a
`json_schema` structured-output response format. Trunchbull does not support
response formats yet, so the compact JSON Schema follows the instruction in
the user prompt (`transformers/index.ts`). Both prompts are copied verbatim
from `src/extract_bench/inference/providers/extract/direct_model_utils.py`.

**Scores will not exactly match upstream's Commercial VLM rows** until
Trunchbull sends the schema as a JSON-schema response format: upstream's rows
were produced with schema-constrained decoding, while these runs rely on the
model following the schema in the prompt. The scorer is identical (see
[Parity](#parity)); the inference setting is not.

The output must be one JSON object. A single Markdown code fence around it is
accepted, because without structured output many models add one. Anything
else (no JSON, an array, truncated output) scores 0, as upstream counts a
document without a valid prediction.

### Grounding (optional)

An output may instead use the evidence form

```json
{
  "extracted_data": { "…": "…" },
  "field_citations": [
    {
      "field_path": "line_items[0].amount",
      "page": 1,
      "bbox": [0.1, 0.2, 0.05, 0.01]
    }
  ]
}
```

where each citation is upstream's coding-agent evidence entry: a dotted field
path with bracketed row indices, a 1-based page, and `[x, y, width, height]`
as fractions of the page from its top-left corner. The grader converts them
with upstream's `citations_from_agent_file` and reports word (bbox) and page
grounding F1 for documents whose reference carries evidence. The default
prompt does not ask for citations, like upstream's VLM pipelines, so plain
runs report no grounding metrics instead of upstream's 0.00. None of the 63
dataset schemas has exactly the top-level properties `extracted_data` and
`field_citations`, so the evidence form cannot be mistaken for an answer.

## Scoring

The grader writes upstream's `<stem>.test.json` sidecar (rebuilt from the
dataset row by upstream's `extract_bench.data.download._write_sidecar`)
into a scratch directory, builds the `InferenceResult` a direct-model
pipeline saves, and runs `ExtractEvaluator().evaluate`, which is what
`extract-bench evaluate run` does per document.

| Trunchbull metric                   | Upstream                                      | Run aggregate                    |
| ----------------------------------- | --------------------------------------------- | -------------------------------- |
| `score` (Value F1, headline)        | `extract_unified_value_f1`                    | mean over documents ("Overall")  |
| `pass_rate` (Perfect documents)     | value F1 = 1.0 (Harbor verifier's `perfect`)  | share of documents ("% Perfect") |
| `value_precision`, `value_recall`   | `extract_unified_value_precision` / `_recall` | mean                             |
| `word_grounding_f1` (evidence form) | `extract_unified_grounded_f1`                 | mean over documents emitting it  |
| `page_grounding_f1` (evidence form) | `extract_unified_page_f1`                     | mean over documents emitting it  |

Upstream averages per-document F1 over all documents and pads failed
documents with 0, which is the same as Trunchbull's mean score. An evaluator
exception caused by the output also scores 0, as upstream's runner records it
as a failed document. Latency is recorded as 0, so the metrics are upstream's
unsuffixed (official 30-minute) view; the benchmark's settings cap a trial at
1,800 s, so no completed trial falls outside it.

## Excluded documents

45 of the 370 upstream documents cannot be carried by the platform's current
limits and are left out; their exclusion is recorded in
`tools/prepare-summary.json` and `provenance.json`.

- 10 PDFs exceed the 10,000,000-byte attachment limit.
- 35 JSON Schemas exceed the 50,000-character case prompt limit (the prompt
  is the instruction plus the compact schema). They come from 6 schemas: the
  Texas W-14 form (180,595 characters, 13 documents), a W-2 batch (77,849
  characters, 4 documents) and four yearly financial-disclosure report schemas
  (538,096 to 549,278 characters, 18 documents).

Raising either limit and rerunning `tools/prepare.sh` brings them back.

| Document                                                            |  PDF bytes | Prompt characters | Reason                   |
| ------------------------------------------------------------------- | ---------: | ----------------: | ------------------------ |
| `long/dd1155_schedule_continuation_0012.pdf`                        | 10,232,566 |            14,773 | PDF over 10 MB           |
| `long/real_ftx_full_corrupted.pdf`                                  | 47,877,537 |             2,425 | PDF over 10 MB           |
| `long/real_imedia_full.pdf`                                         | 11,817,422 |             2,084 | PDF over 10 MB           |
| `long/real_imedia_full_corrupted.pdf`                               | 59,470,077 |             2,084 | PDF over 10 MB           |
| `long/real_oklahoma_unclaimed_2024.pdf`                             | 14,638,730 |             1,622 | PDF over 10 MB           |
| `long/real_sm0801_eco_full_corrupted.pdf`                           | 15,192,047 |             2,935 | PDF over 10 MB           |
| `long/sec_13f_0010_renaissance_technologies.pdf`                    | 13,878,589 |             8,982 | PDF over 10 MB           |
| `medium/arif-2023.pdf`                                              |    869,542 |           541,029 | Schema over prompt limit |
| `medium/bar-lev-2021.pdf`                                           |  1,371,420 |           549,278 | Schema over prompt limit |
| `medium/bar-lev-2022.pdf`                                           |  1,256,477 |           538,096 | Schema over prompt limit |
| `medium/bar-lev-2023.pdf`                                           |    804,005 |           541,029 | Schema over prompt limit |
| `medium/bar-lev-2024.pdf`                                           |  1,070,575 |           548,041 | Schema over prompt limit |
| `medium/becerra-2021.pdf`                                           |  1,994,781 |           549,278 | Schema over prompt limit |
| `medium/becerra-2022.pdf`                                           |  1,725,063 |           538,096 | Schema over prompt limit |
| `medium/becerra-2023.pdf`                                           |  1,508,979 |           541,029 | Schema over prompt limit |
| `medium/becerra-2024.pdf`                                           |  1,397,999 |           548,041 | Schema over prompt limit |
| `medium/bianco-2021.pdf`                                            |    949,976 |           549,278 | Schema over prompt limit |
| `medium/bianco-2022.pdf`                                            |    782,131 |           538,096 | Schema over prompt limit |
| `medium/cabrera-2021.pdf`                                           |  2,831,961 |           549,278 | Schema over prompt limit |
| `medium/cabrera-2022.pdf`                                           |  4,905,933 |           538,096 | Schema over prompt limit |
| `medium/cabrera-2023.pdf`                                           |  5,127,719 |           541,029 | Schema over prompt limit |
| `medium/real_dcd_sumf_full_corrupted.pdf`                           | 11,463,018 |             1,279 | PDF over 10 MB           |
| `medium/real_enotes_deviations_corrupted.pdf`                       | 12,207,378 |             1,851 | PDF over 10 MB           |
| `short/W14-2nd Sub 53269 Revised W14.pdf`                           |  2,417,086 |           180,595 | Schema over prompt limit |
| `short/W14-2nd Sub 55975 Revised W14 ADMIN REVIEWED.pdf`            |  1,582,082 |           180,595 | Schema over prompt limit |
| `short/W14-52342_W14.pdf`                                           |    166,772 |           180,595 | Schema over prompt limit |
| `short/W14-53632_W14 ADMIN REVIEWED.pdf`                            |    837,130 |           180,595 | Schema over prompt limit |
| `short/W14-54500_W14 admin reviewed.pdf`                            |    175,186 |           180,595 | Schema over prompt limit |
| `short/W14-55311_W14 reviewed.pdf`                                  |    158,553 |           180,595 | Schema over prompt limit |
| `short/W14-55711_W14 ADMIN REVIEWED.pdf`                            |    230,725 |           180,595 | Schema over prompt limit |
| `short/W14-57077_W14.pdf`                                           |    247,981 |           180,595 | Schema over prompt limit |
| `short/W14-57728_W14_REVISED.pdf`                                   |    395,875 |           180,595 | Schema over prompt limit |
| `short/W14-58025_W14 Admin Reviewed.pdf`                            |    349,104 |           180,595 | Schema over prompt limit |
| `short/W14-58509_W14 2nd sub revised.pdf`                           |  1,417,572 |           180,595 | Schema over prompt limit |
| `short/W14-58549_W14.pdf`                                           |    755,148 |           180,595 | Schema over prompt limit |
| `short/W14-Atascosa SWD Well No. 4 - W-14 (Updated 01.22.2025).pdf` |     84,826 |           180,595 | Schema over prompt limit |
| `short/W2-27-216874_212740.pdf`                                     |  2,469,120 |            77,849 | Schema over prompt limit |
| `short/W2-27-217184_213122.pdf`                                     |  3,142,777 |            77,849 | Schema over prompt limit |
| `short/W2-27-217314_213200.pdf`                                     |  2,452,145 |            77,849 | Schema over prompt limit |
| `short/W2-27-217884_213729.pdf`                                     |  2,749,135 |            77,849 | Schema over prompt limit |
| `short/arif-2021.pdf`                                               |    469,372 |           549,278 | Schema over prompt limit |
| `short/arif-2022.pdf`                                               |    438,551 |           538,096 | Schema over prompt limit |
| `short/arif-2024.pdf`                                               |    547,245 |           548,041 | Schema over prompt limit |
| `short/bianco-2024.pdf`                                             |    593,057 |           548,041 | Schema over prompt limit |
| `short/viega_price_list_propress_2026.pdf`                          | 14,473,328 |             8,837 | PDF over 10 MB           |

## Grader fit

The grader carries every reference itself (attachment bytes are never sent to
graders). Upstream's sidecars for the 325 cases are 132.4 MB as JSON
(19.7 MB for the largest document) and 9.8 MB gzipped (level 9, mtime 0), so
the grader context (references plus the 6 MB vendored upstream tree) is about
16 MB against the 100 MB limit, with every file far below the 10 MB
protected-object limit. Each reference is decompressed per request.

### Scorer time against the 60 s attempt limit

Graders get 60 s per attempt. Scoring cost grows with the reference, and only
three references are large: `long/real_ofac_ssi_full` (19.7 MB of JSON),
`long/real_ftx_full` (12.8 MB) and `long/real_ishares_iboxx_bond_etfs`
(12.6 MB). Every other case was scored in at most 5.0 s (`long/real_freer_register_full`,
8.8 MB) in either parity pass; the median request took 8 ms. Measured with `parity/timing.py` (perfect, drop, mutate, evidence and a
fully shuffled copy of each, three times, one request at a time):

| Container (6 GB)                | real_ofac_ssi_full | real_ftx_full | real_ishares_iboxx_bond_etfs |
| ------------------------------- | -----------------: | ------------: | ---------------------------: |
| linux/amd64 (emulated), 1 CPU   |             26.5 s |         5.7 s |                        5.0 s |
| linux/amd64 (emulated), 0.5 CPU |             63.8 s |        12.9 s |                       10.6 s |
| linux/arm64 (native), 1 CPU     |             16.8 s |         4.1 s |                        3.9 s |

In the final parity pass the slowest of the 1,950 requests took 27.5 s
(`real_ofac_ssi_full`, one emulated amd64 CPU); an earlier pass that ran
beside upstream's own scoring on the same machine peaked at 41.0 s. Peak container memory for that document was 595 MiB.
The grader therefore declares `standard-2` (1 vCPU, the largest grader
instance): on half a CPU (`standard-1`) the largest reference can exceed
60 s. On `standard-2` every case fits, with the largest at roughly half the
limit. These timings come from a Mac mini, not from Cloudflare's hardware;
the first live run of the largest case should confirm the margin.

## Parity

The grader is proven against upstream's own runner on synthetic predictions
(`parity/`; LlamaIndex publishes no per-system ExtractBench predictions, so
there are no published outputs to replay). For every one of the 325 cases,
`parity/variants.py` derives six deterministic outputs from the reference:
the exact answer, `{}`, rows and values dropped, values reformatted or
changed (case, whitespace, typographic quotes, number formats, reversed lists,
extra keys), the exact answer in the evidence form with perturbed citations,
and the exact answer inside a Markdown fence.

- `parity/upstream_scores.py` scores them with upstream's
  `EvaluationRunner` and the `extract-bench evaluate run` defaults,
  outside Docker, from references rebuilt straight from the Hugging Face rows.
- `parity/grader_scores.py` posts the same output text to the grader
  container (linux/amd64) as a trial would.
- `parity/compare.py` requires exact equality of value F1, precision,
  recall, `passed`, the full set of `extract_unified_*` metrics and, for
  the evidence form, word and page grounding F1.

Result ([`parity/report.json`](./parity/report.json)): **1,950 of 1,950
documents identical**, and every variant's mean equals upstream's aggregate
value F1 exactly (for example 0.8650644895739331 for the dropped variant,
0.8539644490229429 for the reformatted one). Grounding matched on the 294
documents where upstream emits word grounding and the 310 where it emits page
grounding.

**Scorer revision.** This is upstream commit `db98148b` (Dec 9, 2026), which
includes the Dec 8 scoring changes (#212, German dotted dates; #214, folding
typographic quotes). Upstream's Harbor export still pins scorer `2f27f100`,
and leaderboard rows scored before Dec 8 may differ slightly from a rescore at
this revision.

Run it again with `parity/run.sh` (Docker and uv; about 15 minutes).

## Layout

```text
extractbench/                Repository root (self-contained)
├── benchmark.config.ts      metrics, short/medium/long groups, 1,800 s trials, grader
├── evals/extract.ts         the one eval (disclosure: public_sample)
├── transformers/index.ts    one case per document: PDF attachment, schema prompt
├── data/cases.jsonl         case rows (document, PDF hash, schema digest)
├── data/schemas.json        the 63 distinct schemas, compact JSON
├── trunchbull.data.json     dataset manifest (path, sha256, size of every data file)
├── documents/               dataset: generated, never committed (protected)
├── grader/                  grader context: Dockerfile, server.py, pins.json, cases.json
│   ├── upstream/            upstream src/, pyproject.toml, uv.lock, README, LICENSE (unmodified)
│   └── references/          dataset: generated, never committed (protected)
├── tools/                   prepare.sh / prepare.py, write_manifests.py, prepare-summary.json
├── parity/                  grader-vs-upstream parity scripts and report.json
└── README.md, NOTICE, LICENSE.upstream, provenance.json, .trunchbullignore
```

**Dataset files never live in Git.** The PDFs and the reference sidecars are
gitignored here and regenerated by `tools/prepare.sh` from the pinned Hugging
Face revision. Every JSONL file is checked against its pinned sha256 and every
PDF against its LFS sha256 (or Git blob sha1) at that revision, and the
generated files are byte-reproducible. In a Trunchbull Repository they are
protected objects: `.trunchbullignore` covers `documents/` and
`grader/references/`, Git holds pointers, and the bytes live in R2.

## Regenerating and publishing

```sh
benchmarks/extractbench/tools/prepare.sh            # needs Docker; about 550 MB download
python3 -I benchmarks/extractbench/tools/write_manifests.py
benchmarks/extractbench/parity/run.sh               # optional: grader parity, needs uv
```

From a Trunchbull checkout with this repository at `examples/`:

```sh
pnpm benchmarks:official:publish:local -- --only=extractbench
```

Production publication goes through the **Publish official benchmarks**
workflow with `benchmark: extractbench` and the examples commit.

## Licensing

ExtractBench's code and dataset are Apache-2.0 (`LICENSE.upstream`, `NOTICE`).
The source documents were collected by the dataset authors and remain the
property of their publishers. This port redistributes the upstream source
unmodified and fetches the dataset from Hugging Face; it adds only Trunchbull
glue (prompt rendering, grader server, preparation and parity tooling).
