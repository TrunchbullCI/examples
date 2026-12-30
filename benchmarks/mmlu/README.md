# MMLU

An unofficial Trunchbull port of **MMLU: Measuring Massive Multitask Language
Understanding** (Hendrycks, Burns, Basart, Zou, Mazeika, Song and Steinhardt,
ICLR 2021). The MMLU authors do not maintain or endorse this port.

MMLU has 14,042 four-option multiple-choice test questions in 57 subjects,
from elementary mathematics to professional law. This port includes every
test question as one case. Each question is asked **zero-shot** with
upstream's own prompt template, and the model's final answer letter is
graded.

## Provenance

| | |
| --- | --- |
| Upstream code | <https://github.com/hendrycks/test> at `4450500f923c49f1fb1dd3d99108a0bd9717b660` |
| Upstream data | <https://people.eecs.berkeley.edu/~hendrycks/data.tar>, sha256 `bec563ba4bac1d6aaf04141cd7d1605d7a5ca833e38f994051e818489592989b` |
| Licence | MIT (`LICENSE.upstream`) |
| Paper | <https://arxiv.org/abs/2009.03300> |

Files:

- `data/test/<category>.jsonl`: the 57 upstream test CSVs folded into one
  file per upstream category (STEM, humanities, social sciences, other),
  every cell copied verbatim. A transformer takes at most 16 sources, and
  each file stays under the 5 MB limit for committed text.
- `data/upstream/SHA256SUMS`: the sha256 of all 171 dev, val and test CSVs in
  `data.tar`. `data/upstream/README.txt` and `data/upstream/categories.py`
  are upstream's, unchanged.
- `scripts/build_sources.py`: rebuilds or verifies the JSONL files from a
  downloaded `data.tar`, checking the archive digest and every CSV hash:

  ```sh
  curl -LO https://people.eecs.berkeley.edu/~hendrycks/data.tar
  python3 -I scripts/build_sources.py data.tar --check
  ```

- `transformers/index.ts`: renders the prompts and answer keys.
- `evaluators/answer-letter.ts`: reads the chosen letter and grades it.
- `evals/test.ts`: the eval.

## A trial

The prompt is exactly what upstream's `evaluate.py` builds with `-k 0`:

```text
The following are multiple choice questions (with answers) about  high school biology.

<question>
A. <choice>
B. <choice>
C. <choice>
D. <choice>
Answer:
```

The double space after "about" is upstream's: `format_subject()` gives each
word a leading space. The system prompt is: *"Answer the multiple-choice
question. End with exactly `FINAL ANSWER: <letter>`, where <letter> is A, B,
C or D."*

A trial passes when the output clearly chooses the right letter:

- **`FINAL ANSWER: B` decides.** When the output has a `FINAL ANSWER:` line,
  only those lines count, and they must all name the same letter.
- **Without one, a clear letter is enough.** Either the whole output is the
  letter (`B`, `(B)`, `B.`, `**B**`, `B. Duodenum`), or its first or last line
  states it (`Answer: B`, `**Answer:** Option B`, `Therefore, the correct
  answer is B.`). Upper and lower case count the same.
- **Anything else fails**, even when the reasoning is right: no letter, more
  than one (`B and D`, `Answer: A, C, D`), two answers that disagree, a letter
  that appears only in the reasoning, or the text of a choice without its
  letter.

Only the letter is graded: in `B. Duodenum`, the text after it is not checked.
Eleven questions have a choice whose text reads as another choice's letter,
such as `B. F. Skinner` as choice C, or a choice that is just `B`. There, an
answer that could mean either one fails. A lone letter after `FINAL ANSWER:`
is always read as the letter.

The rule is in `evaluators/answer-letter.ts`. Run its tests with Node 24 or
newer:

```sh
node --test evaluators/answer-letter.test.ts
```

The score is accuracy over questions, micro-averaged, which is the paper's
headline metric. Every case is in a subject group (57) and in one of
upstream's four category groups: STEM (3,018 questions), humanities (4,705),
social sciences (3,077) and other (3,242).

Case IDs are `test-<subject>-<row>`, where `<row>` is the zero-based row in
the upstream CSV, padded to four digits. Every case is a public sample,
because the dataset is public.

## Versions

- **1.1** accepts a clear letter without the `FINAL ANSWER:` line. Applied to
  770 GPT-OSS 20B answers first graded under 1.0, it moves accuracy from 59.5%
  to 86.0%, so scores are not comparable with 1.0. The prompts are unchanged.
- **1.0** accepted only `FINAL ANSWER: <letter>`.

## Differences from upstream

- **Zero-shot, not five-shot.** The paper's headline numbers use five dev
  exemplars per subject (`-k 5`). This port uses upstream's own `-k 0`
  template, as OpenAI's simple-evals and most chat-model reports do. Scores
  are therefore not directly comparable with five-shot MMLU results. A
  five-shot release would be about three times as large (54 MB of compiled
  cases instead of 18 MB).
- **The answer letter is generated, not ranked by log-probability.**
  Upstream reads the next-token log-probabilities of ` A`, ` B`, ` C` and
  ` D` after `Answer:` and takes the highest. Trunchbull trials return
  generated text only, so the model is asked to end with
  `FINAL ANSWER: <letter>`. This affects all 14,042 cases. An output that
  does not clearly choose one letter fails, whereas upstream always produces
  a prediction.
- **A system prompt is added** to ask for that final answer. Upstream has
  none.
- **Literal `None` options are kept.** 10 test questions have an option
  whose text is `None`. Upstream's `pandas.read_csv` turns it into `nan` in
  the prompt: `college_computer_science` rows 10 and 94,
  `college_mathematics` rows 8, 21 and 60, `college_physics` row 60, and
  `electrical_engineering` rows 41, 68, 107 and 117. This port shows `None`,
  as written in the data.
- **Known label errors are kept.** Some MMLU answers are wrong (see
  MMLU-Redux). This port keeps upstream's labels verbatim.
- **Splits.** Only `test` is scored. `dev` (the exemplars) and `val`
  (1,531 questions, used for tuning upstream) are not ported as evals, and
  `auxiliary_train` is not included.

## Citation

```bibtex
@article{hendryckstest2021,
  title={Measuring Massive Multitask Language Understanding},
  author={Dan Hendrycks and Collin Burns and Steven Basart and Andy Zou and Mantas Mazeika and Dawn Song and Jacob Steinhardt},
  journal={Proceedings of the International Conference on Learning Representations (ICLR)},
  year={2021}
}
```

Upstream's `data/README.txt` also asks users to cite the ETHICS dataset,
from which some questions come:

```bibtex
@article{hendrycks2021ethics,
  title={Aligning AI With Shared Human Values},
  author={Dan Hendrycks and Collin Burns and Steven Basart and Andrew Critch and Jerry Li and Dawn Song and Jacob Steinhardt},
  journal={Proceedings of the International Conference on Learning Representations (ICLR)},
  year={2021}
}
```
