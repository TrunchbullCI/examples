// ExtractBench case transformer.
//
// Upstream (run-llama/ExtractBench db98148) scores one prediction per
// document. Its direct-model pipelines (*_extract_oneshot_structured_output_file,
// inference/providers/extract/openai_responses.py and anthropic_direct.py)
// send DEFAULT_SYSTEM_PROMPT as the system message and the document with
// DEFAULT_USER_INSTRUCTION as the user message
// (inference/providers/extract/direct_model_utils.py, copied verbatim), and
// pass the JSON Schema as a json_schema response format. Trunchbull has no
// response-format support yet, so the schema follows the instruction in the
// user prompt instead. tools/prepare.py builds the same prompt to check the
// case prompt limit; keep USER_INSTRUCTION and SCHEMA_HEADING identical there.

const DEFAULT_SYSTEM_PROMPT =
  "You are extracting structured data from a document according to the " +
  "provided JSON schema. Return only the JSON that matches the schema. Use " +
  "null for fields not present in the document. When the schema includes a " +
  "list field, populate every relevant row visible in the document - do not " +
  "return an empty list when rows are present."

const USER_INSTRUCTION =
  "Extract every field from the attached document according to the schema. " +
  "Return JSON only. Use null for fields not present in the document. " +
  "Whenever the schema declares a list field, enumerate every row visible in " +
  "the document - do not collapse rows or return an empty list when rows are " +
  "present."

const SCHEMA_HEADING = "\n\nJSON schema:\n"

const SPLITS = new Set(["short", "medium", "long"])

interface CaseRow {
  case: string
  split: string
  document: string
  attachment: string
  sha256: string
  sizeBytes: number
  schema: string
  tags: string[]
}

interface TransformerInput {
  sources: Record<string, { path: string; content: string; sha256: string }>
}

export default {
  name: "ExtractBench one-shot extraction transformer",

  transform({ sources }: TransformerInput) {
    if (!sources.cases || !sources.schemas) {
      throw new Error("ExtractBench requires the cases and schemas sources.")
    }
    const schemas = JSON.parse(sources.schemas.content) as Record<string, string>
    const rows = sources.cases.content
      .split("\n")
      .filter((line) => line.trim())
      .map((line) => JSON.parse(line) as CaseRow)

    const cases = rows.map((row) => {
      if (!SPLITS.has(row.split) || !row.case.startsWith(`${row.split}.`)) {
        throw new Error(`Case ${row.case} has an unknown split ${row.split}.`)
      }
      const schema = schemas[row.schema]
      if (!schema) throw new Error(`Case ${row.case} has no schema ${row.schema}.`)
      return {
        id: row.case,
        groups: [row.split],
        systemPrompt: DEFAULT_SYSTEM_PROMPT,
        prompt: USER_INSTRUCTION + SCHEMA_HEADING + schema,
        description: `ExtractBench ${row.split} document ${row.document}.`,
        attachments: [{ path: row.attachment, mediaType: "application/pdf" as const }],
        data: { case: row.case },
      }
    })

    const ids = new Set(cases.map((benchmarkCase) => benchmarkCase.id))
    if (ids.size !== cases.length) throw new Error("ExtractBench case IDs must be unique.")
    return cases.sort((left, right) => (left.id < right.id ? -1 : left.id > right.id ? 1 : 0))
  },
}
