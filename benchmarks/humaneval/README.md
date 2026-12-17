# HumanEval Trunchbull port

An unofficial port of [HumanEval](https://github.com/openai/human-eval)
(OpenAI, MIT) with [HumanEval+](https://github.com/evalplus/evalplus)
(EvalPlus, Apache-2.0) for Trunchbull. It is not maintained by or affiliated
with OpenAI or the EvalPlus authors and does not replace either project.
Cite the [HumanEval](https://arxiv.org/abs/2107.03374) and
[EvalPlus](https://arxiv.org/abs/2305.01210) papers.

Each case is one of HumanEval's 164 Python tasks: a function signature and
docstring to implement. The grader runs the model's reply with EvalPlus,
vendored unmodified, on HumanEval's original tests and on HumanEval+'s
extended tests, so one trial yields both scores.

| Pin       | Value                                                                                                         |
| --------- | ------------------------------------------------------------------------------------------------------------- |
| EvalPlus  | `evalplus/evalplus` @ `26d6d00bb1fd0fa37f39c99d5290da67891d1c5e`                                              |
| Dataset   | HumanEvalPlus `v0.1.10` (`HumanEvalPlus.jsonl.gz`, sha256 `272720b9…f101`), EvalPlus's default                |
| HumanEval | `openai/human-eval` @ `b9453e8f1865df0a0057a1383767caa400acfbcf` (attribution; tasks come from HumanEvalPlus) |
| Prompt    | EvalPlus's chat prompt (`evalplus/codegen.py`, `provider/openai.py`)                                          |
| Scorer    | `evalplus.sanitize.sanitize`, then `evalplus.evaluate.check_correctness`                                      |
| Python    | 3.11 (EvalPlus's own Dockerfile), dependencies hashed in `grader/requirements.txt`                            |
| Cases     | 164 of 164                                                                                                    |

Exact hashes for every vendored and generated file are in
[`provenance.json`](./provenance.json)
(`python3 -I tools/write_provenance.py --check`).

## Data

The HumanEvalPlus release file holds the canonical solutions and the test
inputs. It is not committed: `tools/prepare.sh` downloads it into
`grader/data/`, checks its sha256 and checks that `data/prompts.jsonl` was
built from it. In a Trunchbull Repository it is a protected object
(`trunchbull.data.json`, `.trunchbullignore`), baked into the grader image
and absent from the public source, so the public Repository does not hand
out the reference solutions. `data/prompts.jsonl` carries only each task's
id, entry point and prompt (`tools/build_prompts.py`).

## Task and prompt

EvalPlus prompts a chat model (`OpenAIChatDecoder`) with one user message
and no system prompt:

````text
Please provide a self-contained Python script that solves the following problem in a markdown code block:
```python
<the task prompt, stripped>
```
````

`transformers/index.ts` builds exactly that message from HumanEvalPlus's
prompt. Upstream samples greedily (temperature 0); the temperature is a run
setting in Trunchbull, so set it to 0 for comparable numbers.

## Scoring

The grader does what `evalplus.codegen` and `evalplus.evaluate` do for one
greedy sample:

1. `sanitize(reply, entrypoint)` extracts the code block and keeps the entry
   point and the functions, classes, imports and globals it depends on.
2. `check_correctness` runs it on the base inputs (HumanEval's original
   tests) and the plus inputs (HumanEval+), against expected outputs that
   `get_groundtruth` computes from the canonical solutions when the grader
   starts. Time limits are EvalPlus's: per input, 4x the canonical
   solution's time on the same machine and at least 4 s. It stops at the
   first failing input, EvalPlus's default.

| Trunchbull metric  | EvalPlus                                 | Run aggregate                   |
| ------------------ | ---------------------------------------- | ------------------------------- |
| `score` (headline) | `humaneval (base tests)` pass@1          | mean over tasks = greedy pass@1 |
| `plus_pass`        | `humaneval+ (base + extra tests)` pass@1 | mean over tasks = greedy pass@1 |

Each trial's grader details hold the base and plus status, how many inputs
ran and passed, and the sanitized solution.

### Differences from `evalplus.evaluate`

The platform gives a grader 60 seconds per request. EvalPlus allows each of
its two checks up to 61 seconds, so the grader:

- runs the plus inputs only when the base inputs pass. A HumanEval+ pass
  needs both, so no score changes;
- runs each check in its own process group under a 45-second budget for the
  request and kills what is still running at the deadline, counting it as a
  timeout. Only a solution slow enough to spend more than 45 seconds across
  all of a task's inputs, while staying under each per-input limit, can
  score differently from EvalPlus; it would pass upstream and fail here.
  The slowest check among the 820 replayed samples below took 12.3 s;
- grades one request at a time per container and answers 503 to a request
  that cannot start within 10 seconds, which the platform retries.

## Parity

`parity/run.sh` replays EvalPlus's published greedy HumanEval samples
(release `v0.1.0`, five models) through upstream's `sanitize` and
`evaluate` in the grader image and through the grader, and compares every
task's base and plus result. It also sends every canonical solution, which
must pass both.

| Samples (EvalPlus v0.1.0)     | HumanEval pass@1 | HumanEval+ pass@1 | Mismatches |
| ----------------------------- | ---------------: | ----------------: | ---------: |
| `gpt-4_temp_0.0`              |   145/164, 88.4% |    132/164, 80.5% |          0 |
| `gpt-4-1106-preview_temp_0.0` |   143/164, 87.2% |    136/164, 82.9% |          0 |
| `chatgpt_temp_0.0`            |   120/164, 73.2% |    106/164, 64.6% |          0 |
| `code-llama-13b_temp_0.0`     |    70/164, 42.7% |     62/164, 37.8% |          0 |
| `codegen-2b_temp_0.0`         |    40/164, 24.4% |     35/164, 21.3% |          0 |

The numbers are for the current HumanEvalPlus v0.1.10 and may differ from
the leaderboard entries recorded on older dataset versions. All 164
canonical solutions pass ([`parity/report.json`](./parity/report.json)).
`parity/adversarial.py` checks hostile replies (no code, an infinite loop,
`os._exit`, an 8 GiB allocation, busy threads, a correct but very slow
solution); every one is answered within 46 seconds.

## Layout

- `benchmark.config.ts`, `evals/humaneval.ts`, `transformers/index.ts`: the
  benchmark, its one eval and the case transformer.
- `data/prompts.jsonl`: the task prompts.
- `grader/`: the grader container (`server.py`, grader protocol v1), hashed
  `requirements.txt`, `pins.json` and the vendored EvalPlus package.
- `parity/`: the parity replay, canonical and adversarial checks, and the
  report.
- `tools/`: `prepare.sh` (fetch the dataset), `build_prompts.py` and
  `write_provenance.py`.
