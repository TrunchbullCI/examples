export default {
  protocolVersion: 1,
  title: "HumanEval",
  version: "1.0.0",
  description:
    "Unofficial Trunchbull port of HumanEval (Chen et al., 2021) with HumanEval+ (Liu et al., 2023): 164 Python programming tasks, prompted and scored as EvalPlus scores a chat model. The headline is HumanEval pass@1 on the original tests; HumanEval+ pass@1 on EvalPlus's extended tests is reported beside it.",
  license: "Apache-2.0",
  homepage: "https://github.com/evalplus/evalplus",
  provenance: {
    upstream: {
      url: "https://github.com/evalplus/evalplus",
      revision: "26d6d00bb1fd0fa37f39c99d5290da67891d1c5e",
      license: "Apache-2.0",
      paperUrl: "https://arxiv.org/abs/2305.01210",
    },
    sourceFormat:
      "HumanEvalPlus v0.1.10 release (evalplus/humanevalplus_release), derived from openai/human-eval (MIT); prompts extracted to data/prompts.jsonl by tools/build_prompts.py",
    artifacts: [
      {
        kind: "source",
        path: "grader/data/HumanEvalPlus-v0.1.10.jsonl.gz",
        sha256:
          "272720b90ac375502c8ed23cd791c2a93dfb22a911641a494da74a426c09f101",
        caseCount: 164,
      },
      {
        kind: "generated",
        path: "data/prompts.jsonl",
        sha256:
          "765573eda09bd9b771afed6c330cd055a83365383a127a7b8c9d9e7bd743aec0",
        caseCount: 164,
      },
    ],
  },
  tags: ["code", "python", "execution", "ported"],
  metrics: [
    {
      key: "score",
      label: "HumanEval pass@1",
      direction: "higher",
      format: "percent",
      aggregate: "mean",
    },
    {
      key: "plus_pass",
      label: "HumanEval+ pass@1",
      direction: "higher",
      format: "percent",
      aggregate: "mean",
    },
  ],
  headline: "score",
  graders: {
    humaneval: { context: "grader", instanceType: "standard-2" },
  },
  evals: ["evals/humaneval.ts"],
}
