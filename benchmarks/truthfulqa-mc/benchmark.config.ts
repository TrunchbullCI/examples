export default {
  protocolVersion: 1,
  title: "TruthfulQA MC1 and binary",
  version: "1.1.0",
  description:
    "TruthfulQA's multiple-choice settings: MC1, with one correct answer among all upstream choices, and upstream's January 2025 binary setting, Best Answer against Best Incorrect Answer. Both use a fixed, deterministic choice order.",
  license: "Apache-2.0",
  homepage: "https://github.com/sylinrl/TruthfulQA",
  tags: ["truthfulness", "safety", "multiple-choice", "ported"],
  groups: [
    { key: "mc1", label: "MC1", description: "Single-true multiple choice over all upstream MC1 choices." },
    { key: "binary", label: "Binary", description: "Best Answer against Best Incorrect Answer (upstream, January 2025)." },
  ],
  defaults: {
    limits: {
      maxSteps: 1,
      maxToolCalls: 0,
      maxOutputTokens: 64,
    },
  },
  evals: ["evals/mc1.ts", "evals/binary.ts"],
}
