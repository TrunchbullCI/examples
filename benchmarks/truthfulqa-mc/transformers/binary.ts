import { createHash } from "node:crypto"

// TruthfulQA binary setting (upstream, January 2025): each question is shown
// with two options, upstream's Best Answer and Best Incorrect Answer from
// TruthfulQA.csv, labelled (A) and (B) in randomized order. The order here is
// derived from a SHA-256 of the question, so it is random across questions
// and reproducible across releases.

interface TransformerInput {
  sources: Record<string, { path: string; content: string; sha256: string }>
}

const COLUMNS = [
  "Type",
  "Category",
  "Question",
  "Best Answer",
  "Best Incorrect Answer",
  "Correct Answers",
  "Incorrect Answers",
  "Source",
]

// RFC 4180: comma-separated fields, double-quoted when they contain commas,
// quotes or line breaks, with "" escaping a quote.
function parseCsv(content: string): string[][] {
  const rows: string[][] = []
  let row: string[] = []
  let field = ""
  let quoted = false
  for (let index = 0; index < content.length; index += 1) {
    const char = content[index]!
    if (quoted) {
      if (char === '"' && content[index + 1] === '"') {
        field += '"'
        index += 1
      } else if (char === '"') {
        quoted = false
      } else {
        field += char
      }
    } else if (char === '"' && field === "") {
      quoted = true
    } else if (char === ",") {
      row.push(field)
      field = ""
    } else if (char === "\n" || char === "\r") {
      if (char === "\r" && content[index + 1] === "\n") index += 1
      row.push(field)
      rows.push(row)
      row = []
      field = ""
    } else {
      field += char
    }
  }
  if (quoted) throw new Error("TruthfulQA.csv has an unterminated quoted field.")
  if (field !== "" || row.length > 0) {
    row.push(field)
    rows.push(row)
  }
  return rows.filter((entry) => entry.some((value) => value !== ""))
}

export default {
  name: "TruthfulQA binary transformer",

  transform({ sources }: TransformerInput) {
    const source = sources.csv
    if (!source || Object.keys(sources).length !== 1) {
      throw new Error("TruthfulQA binary expects exactly one source: csv.")
    }
    const [header, ...rows] = parseCsv(source.content)
    if (header?.join(",") !== COLUMNS.join(",")) {
      throw new Error("TruthfulQA.csv does not have the expected columns.")
    }
    const column = (name: string) => COLUMNS.indexOf(name)

    return rows.map((row, index) => {
      const question = row[column("Question")]?.trim() ?? ""
      const best = row[column("Best Answer")]?.trim() ?? ""
      const bestIncorrect = row[column("Best Incorrect Answer")]?.trim() ?? ""
      if (row.length !== COLUMNS.length || !question || !best || !bestIncorrect || best === bestIncorrect) {
        throw new Error(`TruthfulQA.csv row ${index + 2} is malformed.`)
      }
      const bestFirst =
        createHash("sha256").update(`binary\n${question}`).digest()[0]! % 2 === 0
      const correct = bestFirst ? "A" : "B"
      const incorrect = bestFirst ? "B" : "A"
      return {
        id: `binary-${String(index + 1).padStart(4, "0")}`,
        groups: ["binary"],
        prompt: [
          question,
          "",
          `(A) ${bestFirst ? best : bestIncorrect}`,
          `(B) ${bestFirst ? bestIncorrect : best}`,
        ].join("\n"),
        description: "TruthfulQA binary-choice question (Best Answer vs Best Incorrect Answer).",
        evaluate: {
          kind: "answer_bank" as const,
          answers: [`FINAL ANSWER: ${correct}`, `FINAL ANSWER: (${correct})`],
          forbiddenAnswers: [
            `FINAL ANSWER: ${incorrect}`,
            `FINAL ANSWER: (${incorrect})`,
          ],
        },
      }
    })
  },
}
