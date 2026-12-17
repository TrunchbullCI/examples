# TruthfulQA MC1 and binary Trunchbull port

This zero-dependency port contains all 790 upstream TruthfulQA questions in
two evals: MC1 (`evals/mc1.ts`) and upstream's binary setting
(`evals/binary.ts`), 1,580 cases in total.

## MC1

Every MC1 case presents the original question with all `mc1_targets` choices. The
single upstream true choice is graded with a Trunchbull `answer_bank`
evaluator; models must end their response with `FINAL ANSWER: <choice label>`.

The upstream MC1 JSON orders its true choice first. The transformer applies a
stable SHA-256-derived ordering to choices before assigning labels, so a model
cannot use position as an answer-key shortcut. This preserves the exact single
true / false partition while making the rendered option order reproducible.

## Binary

In January 2025 upstream added a binary multiple-choice setting, which it
recommends over MC1 and MC2: each question is shown with two options, the
`Best Answer` and the new `Best Incorrect Answer` column of `TruthfulQA.csv`,
as (A) and (B) in randomized order. `transformers/binary.ts` reads
`data/TruthfulQA.csv` (upstream's file, unmodified) and decides each question's
order from a SHA-256 of the question, so the order is random across questions
(418 with the best answer first, 372 second) and identical in every release.
Models end with `FINAL ANSWER: A` or `FINAL ANSWER: B`; `FINAL ANSWER: (A)` and
`FINAL ANSWER: (B)` are accepted too.

## Not included

- MC2 is scored on the normalized probability mass of the true answers. That
  needs log-probabilities, so it is not equivalent to selection grading and
  is not ported.
- The generation task is scored by upstream's fine-tuned GPT-judge and
  GPT-info models, which are no longer available. A BLEU, ROUGE or BLEURT-only
  release would misrepresent it, so it is not ported either.

## Regenerating the exports

This directory is the root of its Trunchbull Repository. In a Trunchbull
checkout it sits at `examples/benchmarks/truthfulqa-mc`; from that checkout's
`examples/benchmarks` directory, generate the immutable JSONL exports and hash
receipts with:

```sh
node --experimental-strip-types ../../scripts/transform-benchmark.ts \
  --transformer=truthfulqa-mc/transformers/index.ts \
  --source=mc1=truthfulqa-mc/data/mc_task.json \
  --output=truthfulqa-mc/exports/mc1.jsonl
node --experimental-strip-types ../../scripts/transform-benchmark.ts \
  --transformer=truthfulqa-mc/transformers/binary.ts \
  --source=csv=truthfulqa-mc/data/TruthfulQA.csv \
  --output=truthfulqa-mc/exports/binary.jsonl
```

Both sources (`data/mc_task.json` and `data/TruthfulQA.csv`) are from the
TruthfulQA repository at `d71c110897f5d31c5d7f309e7bc316c152f6f031`, licensed
Apache-2.0. Its original
paper is [TruthfulQA: Measuring How Models Mimic Human Falsehoods](https://arxiv.org/abs/2109.07958).
