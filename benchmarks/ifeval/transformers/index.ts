// IFEval transformer: one case per upstream prompt.
//
// The source is upstream's own data/input_data.jsonl, vendored unmodified in
// the grader context (grader/upstream/instruction_following_eval/data/), so
// the prompts the model sees and the prompts the grader checks against are
// the same file. The prompt is sent verbatim with no system prompt, as in
// upstream's GPT-4 run. The grader looks the instructions up by key.

type Row = {
  key: number
  prompt: string
  instruction_id_list: string[]
  kwargs: Array<Record<string, unknown>>
}

type Source = { path: string; content: string; sha256: string }

const CATEGORIES = [
  "change_case",
  "combination",
  "detectable_content",
  "detectable_format",
  "keywords",
  "language",
  "length_constraints",
  "punctuation",
  "startend",
]

export default {
  name: "IFEval prompts (upstream input_data.jsonl)",
  transform({ sources }: { sources: Record<string, Source> }) {
    if (!sources.inputs || Object.keys(sources).length !== 1) {
      throw new Error("IFEval expects exactly one source: inputs.")
    }
    const rows = sources.inputs.content
      .split("\n")
      .filter((line) => line.trim() !== "")
      .map((line) => JSON.parse(line) as Row)
    const keys = new Set<number>()
    return rows.map((row) => {
      if (!Number.isInteger(row.key) || keys.has(row.key)) {
        throw new Error("IFEval keys must be unique integers.")
      }
      keys.add(row.key)
      if (row.instruction_id_list.length !== row.kwargs.length) {
        throw new Error("IFEval row " + row.key + " has mismatched kwargs.")
      }
      const groups = [
        ...new Set(row.instruction_id_list.map((id) => id.split(":")[0])),
      ].sort()
      for (const group of groups) {
        if (!CATEGORIES.includes(group)) {
          throw new Error("Unknown IFEval instruction category " + group)
        }
      }
      return {
        id: "ifeval-" + row.key,
        groups,
        prompt: row.prompt,
        data: { key: row.key },
      }
    })
  },
}
