export default {
  id: "extract",
  title: "ExtractBench schema-guided extraction",
  description:
    "Extracts one JSON object from each ExtractBench document according to its JSON Schema and scores it with upstream ExtractBench's evaluator.",
  disclosure: "public_sample",
  cases: {
    transformer: "../transformers/index.ts",
    sources: { cases: "../data/cases.jsonl", schemas: "../data/schemas.json" },
  },
  evaluate: { kind: "container", grader: "extractbench" },
}
