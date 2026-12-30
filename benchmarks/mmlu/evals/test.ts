export default {
  id: "test",
  title: "MMLU test",
  description:
    "Zero-shot MMLU test question, rendered with upstream's evaluate.py prompt and graded on the letter the answer chooses.",
  systemPrompt:
    "Answer the multiple-choice question. End with exactly `FINAL ANSWER: <letter>`, where <letter> is A, B, C or D.",
  disclosure: "public_sample",
  cases: {
    transformer: "../transformers/index.ts",
    sources: {
      humanities: "../data/test/humanities.jsonl",
      other: "../data/test/other.jsonl",
      social_sciences: "../data/test/social_sciences.jsonl",
      stem: "../data/test/stem.jsonl",
    },
  },
  evaluate: {
    kind: "custom",
    evaluatorKey: "evaluators/answer-letter.ts#default",
    sourcePath: "evaluators/answer-letter.ts",
  },
}
