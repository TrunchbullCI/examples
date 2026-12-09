export default {
  protocolVersion: 1,
  title: "ExtractBench",
  version: "1.0.0",
  description:
    "Unofficial Trunchbull port of LlamaIndex ExtractBench. Each case attaches one enterprise PDF and its JSON Schema, and the model returns one JSON object. Scores come from upstream ExtractBench's own evaluator.",
  license: "Apache-2.0",
  homepage: "https://github.com/run-llama/ExtractBench",
  provenance: {
    upstream: {
      url: "https://github.com/run-llama/ExtractBench",
      revision: "db98148b2ce14a719dc36d932116e3e6b5cf9ff6",
      license: "Apache-2.0",
      paperUrl: "https://arxiv.org/abs/2607.29677",
    },
    sourceFormat:
      "Hugging Face dataset llamaindex/ExtractBench at revision cf8568882e56774bc550a58e054d88620176eb27",
  },
  tags: ["document-extraction", "pdf", "json-schema", "structured-output", "ported"],
  metrics: [
    {
      key: "score",
      label: "Value F1",
      direction: "higher",
      format: "percent",
      aggregate: "mean",
    },
    {
      key: "pass_rate",
      label: "Perfect documents",
      direction: "higher",
      format: "percent",
      aggregate: "mean",
    },
    {
      key: "value_precision",
      label: "Value precision",
      direction: "higher",
      format: "percent",
      aggregate: "mean",
    },
    {
      key: "value_recall",
      label: "Value recall",
      direction: "higher",
      format: "percent",
      aggregate: "mean",
    },
    {
      // Reported only for outputs in the evidence form (see README).
      key: "word_grounding_f1",
      label: "Word grounding F1",
      direction: "higher",
      format: "percent",
      aggregate: "mean",
    },
    {
      key: "page_grounding_f1",
      label: "Page grounding F1",
      direction: "higher",
      format: "percent",
      aggregate: "mean",
    },
  ],
  headline: "score",
  groups: [
    { key: "short", label: "Short", description: "Short documents (upstream split short)." },
    { key: "medium", label: "Medium", description: "Medium documents (upstream split medium)." },
    { key: "long", label: "Long", description: "Long documents (upstream split long)." },
  ],
  settings: [
    {
      // Upstream's official view scores a document only when its prediction
      // finished within 30 minutes (evaluation/scoring_windows.py).
      key: "default",
      label: "30 minutes per document",
      trialTimeoutSeconds: 1800,
      default: true,
    },
  ],
  graders: {
    extractbench: { context: "grader", instanceType: "standard-2" },
  },
}
