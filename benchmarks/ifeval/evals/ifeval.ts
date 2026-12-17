export default {
  id: "ifeval",
  title: "IFEval",
  description:
    "One IFEval prompt with verifiable instructions, checked by upstream's own instruction checker in a grader container.",
  disclosure: "public_sample",
  cases: {
    transformer: "../transformers/index.ts",
    sources: {
      inputs:
        "../grader/upstream/instruction_following_eval/data/input_data.jsonl",
    },
  },
  evaluate: { kind: "container", grader: "ifeval" },
}
