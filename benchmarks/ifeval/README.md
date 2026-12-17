# IFEval Trunchbull port

An unofficial port of [IFEval](https://github.com/google-research/google-research/tree/master/instruction_following_eval)
(Google Research, Apache-2.0) for Trunchbull. It is not maintained by or
affiliated with Google Research and does not replace the upstream project.
Cite the [paper](https://arxiv.org/abs/2311.07911) and report issues upstream.

Each case is one of IFEval's 541 prompts, each carrying one to three
verifiable instructions ("answer in fewer than 200 words", "wrap the whole
response in double quotes", "include the keywords ..."), 834 in total. The
grader checks the response with upstream's own instruction checker,
vendored unmodified.

| Pin           | Value                                                                                                       |
| ------------- | ----------------------------------------------------------------------------------------------------------- |
| Upstream code | `google-research/google-research` `instruction_following_eval` @ `e6890f85757dd84e27ca6df2dd30651dafad28e0` |
| Prompts       | Upstream `data/input_data.jsonl` (541 prompts, 834 instructions), sha256 `67ffeee0…4d49`                    |
| Scorer        | Upstream `evaluation_lib.test_instruction_following_strict` / `_loose`                                      |
| Checker deps  | `nltk` 3.8.1 with `punkt` from `nltk_data` @ `1d3c34b4`, `langdetect` 1.0.9, `absl-py`, `immutabledict`     |
| Cases         | 541 of 541                                                                                                  |

Exact hashes for every vendored file are in [`provenance.json`](./provenance.json)
(`python3 -I tools/write_provenance.py --check`).

## Task and prompt

The prompt is sent verbatim as the user message, with no system prompt,
as upstream generated its GPT-4 responses. The model's whole output is the
response that is checked; nothing is stripped or extracted.

The case source is upstream's `data/input_data.jsonl` inside the grader
context (`grader/upstream/instruction_following_eval/data/`), so the prompts
the model sees and the prompts the grader checks are one file. Cases carry
only the prompt key; the grader looks up the instructions and their
arguments by key.

Groups are upstream's instruction categories (`change_case`,
`detectable_format`, `keywords`, ...). A prompt is in every category one of
its instructions belongs to.

## Scoring

The grader runs what upstream's `evaluation_main` does for one prompt:
`test_instruction_following_strict` and `test_instruction_following_loose`
on the response.

| Trunchbull metric    | Upstream                          | Run aggregate                            |
| -------------------- | --------------------------------- | ---------------------------------------- |
| `score` (headline)   | prompt-level strict accuracy      | mean over prompts, as upstream           |
| `prompt_loose`       | prompt-level loose accuracy       | mean over prompts, as upstream           |
| `instruction_strict` | instruction-level strict accuracy | mean of per-prompt fractions (see below) |
| `instruction_loose`  | instruction-level loose accuracy  | mean of per-prompt fractions (see below) |

Upstream's instruction-level accuracy pools all 834 instructions, so prompts
with more instructions weigh more. Trunchbull averages per-case metrics, so
the instruction-level metrics here are the mean over prompts of each
prompt's followed fraction. They are close but not identical to upstream's
pooled numbers; the per-instruction results are in each trial's grader
details (`details.instructions`), from which the pooled figure can be
recomputed. The prompt-level numbers are exact.

### Determinism

Upstream leaves two things to chance, and the grader pins both:

- `langdetect` (used by `language:response_language`) is seeded
  (`DetectorFactory.seed = 0`).
- Python's `random` is reseeded before each evaluation. Two prompts, keys
  1122 and 1129, ask for a `keywords:letter_frequency` of `#` and `!`.
  Upstream's `LetterFrequencyChecker` rejects non-letters and substitutes
  `random.choice(string.ascii_letters)` each time it builds the
  instruction, so upstream scores these two instructions differently from
  run to run. The grader always draws the same letter, so a response always
  gets the same score.

## Parity

`parity/run.sh` replays upstream's 541 GPT-4 responses
(`parity/input_response_data_gpt4_20231107_145030.jsonl`) through upstream's
`evaluation_main` five times and through the grader, and compares every
instruction's strict and loose result. Upstream's response file still has
the pre-June-2024 prompt for key 2785 ("at least one placeholder", now "at
least 3 placeholders"), so upstream's own `evaluation_main` stops with a
`KeyError` on it; `parity.py` updates that one prompt on both sides and
leaves the response unchanged.

Result ([`parity/report.json`](./parity/report.json)): 0 mismatches against
every upstream run across 541 prompts and 834 instructions. The only
differences are the two random instructions above; two of the five upstream
runs agree with the grader on every instruction.

| Replay of the GPT-4 responses      | Prompt-level strict | Prompt-level loose | Instruction-level strict (pooled) | Instruction-level loose (pooled) |
| ---------------------------------- | ------------------: | -----------------: | --------------------------------: | -------------------------------: |
| Grader                             |              77.08% |             79.67% |                            83.69% |                           85.61% |
| Upstream `evaluation_main`, 5 runs |    76.71% to 77.08% |   79.30% to 79.67% |                  83.45% to 83.69% |                 85.37% to 85.61% |

The upstream range comes only from keys 1122 and 1129.

## Layout

- `benchmark.config.ts`, `evals/ifeval.ts`, `transformers/index.ts`: the
  benchmark, its one eval and the case transformer.
- `grader/`: the grader container (`server.py`, grader protocol v1),
  hashed `requirements.txt`, `pins.json` and the vendored upstream code.
- `parity/`: the parity replay and its report.
- `tools/write_provenance.py`: writes and checks `provenance.json`.
