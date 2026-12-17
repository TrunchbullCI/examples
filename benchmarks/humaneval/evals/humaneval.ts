export default {
  id: "humaneval",
  title: "HumanEval and HumanEval+",
  description:
    "One HumanEval task: write the Python function from its signature and docstring. The grader runs it with EvalPlus on HumanEval's original tests (score) and on HumanEval+'s extended tests (plus_pass).",
  disclosure: "public_sample",
  cases: {
    transformer: "../transformers/index.ts",
    sources: { prompts: "../data/prompts.jsonl" },
  },
  evaluate: { kind: "container", grader: "humaneval" },
}
