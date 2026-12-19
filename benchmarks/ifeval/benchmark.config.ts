export default {
  protocolVersion: 1,
  title: "IFEval",
  version: "1.0.0",
  description:
    "Unofficial Trunchbull port of IFEval (Zhou et al., 2023): all 541 prompts with 834 verifiable instructions, scored by upstream's own instruction checker, vendored unmodified in a grader container. The headline is prompt-level strict accuracy.",
  license: "Apache-2.0",
  homepage:
    "https://github.com/google-research/google-research/tree/master/instruction_following_eval",
  provenance: {
    upstream: {
      url: "https://github.com/google-research/google-research/tree/master/instruction_following_eval",
      revision: "e6890f85757dd84e27ca6df2dd30651dafad28e0",
      license: "Apache-2.0",
      paperUrl: "https://arxiv.org/abs/2311.07911",
    },
    sourceFormat:
      "Upstream instruction_following_eval/data/input_data.jsonl, vendored unmodified in the grader context with the upstream checker",
    artifacts: [
      {
        kind: "source",
        path: "grader/upstream/instruction_following_eval/data/input_data.jsonl",
        sha256:
          "67ffeee0fcb87c317c5b08a2de85557b4a7e96ada6178aa645b4954fe4b53d49",
        caseCount: 541,
      },
    ],
  },
  tags: ["instruction-following", "verifiable", "ported"],
  metrics: [
    {
      key: "score",
      label: "Prompt-level strict",
      direction: "higher",
      format: "percent",
      aggregate: "mean",
    },
    {
      key: "prompt_loose",
      label: "Prompt-level loose",
      direction: "higher",
      format: "percent",
      aggregate: "mean",
    },
    {
      key: "instruction_strict",
      label: "Instruction-level strict (per-prompt mean)",
      direction: "higher",
      format: "percent",
      aggregate: "mean",
    },
    {
      key: "instruction_loose",
      label: "Instruction-level loose (per-prompt mean)",
      direction: "higher",
      format: "percent",
      aggregate: "mean",
    },
  ],
  headline: "score",
  groups: [
    { key: "change_case", label: "Change case" },
    { key: "combination", label: "Combination" },
    { key: "detectable_content", label: "Detectable content" },
    { key: "detectable_format", label: "Detectable format" },
    { key: "keywords", label: "Keywords" },
    { key: "language", label: "Language" },
    { key: "length_constraints", label: "Length constraints" },
    { key: "punctuation", label: "Punctuation" },
    { key: "startend", label: "Start and end" },
  ],
  graders: {
    ifeval: { context: "grader", instanceType: "standard-1" },
  },
  evals: ["evals/ifeval.ts"],
}
