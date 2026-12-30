// MMLU (Hendrycks et al., ICLR 2021). Group keys follow upstream
// categories.py, as transformers/index.ts assigns them.

const SUBJECTS = [
  "abstract_algebra", "anatomy", "astronomy", "business_ethics", "clinical_knowledge",
  "college_biology", "college_chemistry", "college_computer_science", "college_mathematics",
  "college_medicine", "college_physics", "computer_security", "conceptual_physics",
  "econometrics", "electrical_engineering", "elementary_mathematics", "formal_logic",
  "global_facts", "high_school_biology", "high_school_chemistry",
  "high_school_computer_science", "high_school_european_history", "high_school_geography",
  "high_school_government_and_politics", "high_school_macroeconomics",
  "high_school_mathematics", "high_school_microeconomics", "high_school_physics",
  "high_school_psychology", "high_school_statistics", "high_school_us_history",
  "high_school_world_history", "human_aging", "human_sexuality", "international_law",
  "jurisprudence", "logical_fallacies", "machine_learning", "management", "marketing",
  "medical_genetics", "miscellaneous", "moral_disputes", "moral_scenarios", "nutrition",
  "philosophy", "prehistory", "professional_accounting", "professional_law",
  "professional_medicine", "professional_psychology", "public_relations",
  "security_studies", "sociology", "us_foreign_policy", "virology", "world_religions",
]

const label = (subject: string) => {
  const words = subject.split("_").join(" ").replace(/\bus\b/g, "US")
  return words.charAt(0).toUpperCase() + words.slice(1)
}

export default {
  protocolVersion: 1,
  title: "MMLU",
  version: "1.1.0",
  description:
    "Unofficial Trunchbull port of MMLU (Hendrycks et al., ICLR 2021): all 14,042 four-option test questions across 57 subjects, asked zero-shot with upstream's evaluate.py prompt and graded on the letter the answer chooses. Upstream ranks the A-D log-probabilities instead; see the README.",
  license: "MIT",
  homepage: "https://github.com/hendrycks/test",
  provenance: {
    upstream: {
      url: "https://github.com/hendrycks/test",
      revision: "4450500f923c49f1fb1dd3d99108a0bd9717b660",
      license: "MIT",
      paperUrl: "https://arxiv.org/abs/2009.03300",
    },
    sourceFormat:
      "Upstream data.tar (sha256 bec563ba…989b): headerless CSVs per subject and split; the 57 test CSVs folded verbatim into one JSONL per category by scripts/build_sources.py",
    artifacts: [
      {
        kind: "source",
        path: "data/upstream/SHA256SUMS",
        sha256:
          "a8c4acec2313088f47b174319b858c02d40d032e8b1ac12d8a4e90a28eb67f7b",
      },
      {
        kind: "generated",
        path: "data/test/humanities.jsonl",
        sha256:
          "90488ee668748417283e9098ffa91c97b6227816b72c0333c0c2b454111fdbae",
        caseCount: 4705,
      },
      {
        kind: "generated",
        path: "data/test/other.jsonl",
        sha256:
          "fac6ff83001663fa566eb1778a1d11ab8700e1e5ab65a003b22189e7f81029af",
        caseCount: 3242,
      },
      {
        kind: "generated",
        path: "data/test/social_sciences.jsonl",
        sha256:
          "091650c55143af2c7ab395144185ea9d25cef28fbff36283825c895e2ff3be1f",
        caseCount: 3077,
      },
      {
        kind: "generated",
        path: "data/test/stem.jsonl",
        sha256:
          "23bebea4801595ecddf34ce56b1d3efc109bd3ab4377c897095846ed81206c76",
        caseCount: 3018,
      },
    ],
  },
  tags: ["knowledge", "reasoning", "multiple-choice", "ported"],
  groups: [
    { key: "stem", label: "STEM", description: "Upstream category STEM." },
    { key: "humanities", label: "Humanities", description: "Upstream category humanities." },
    { key: "social_sciences", label: "Social sciences", description: "Upstream category social sciences." },
    { key: "other", label: "Other", description: "Upstream category other (business, health, misc.)." },
    ...SUBJECTS.map((subject) => ({ key: subject, label: label(subject) })),
  ],
  evals: ["evals/test.ts"],
}
