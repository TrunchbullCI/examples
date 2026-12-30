// MMLU transformer: renders upstream's zero-shot prompt for every test
// question.
//
// The prompt is what gen_prompt() and format_example() in upstream
// evaluate.py (hendrycks/test@4450500f) produce with -k 0, including the
// double space after "about" that format_subject() adds. The sources are
// data/test/<category>.jsonl, built verbatim from the upstream CSVs by
// scripts/build_sources.py, one per upstream category.

import { chosenLetter } from "../evaluators/answer-letter"

type Row = {
  subject: string
  index: number
  question: string
  choices: [string, string, string, string]
  answer: "A" | "B" | "C" | "D"
}

type Source = { path: string; content: string; sha256: string }

const LETTERS = ["A", "B", "C", "D"] as const

// Upstream categories.py: subject -> subcategory -> category.
const SUBCATEGORY: Record<string, string> = {
  abstract_algebra: "math",
  anatomy: "health",
  astronomy: "physics",
  business_ethics: "business",
  clinical_knowledge: "health",
  college_biology: "biology",
  college_chemistry: "chemistry",
  college_computer_science: "computer science",
  college_mathematics: "math",
  college_medicine: "health",
  college_physics: "physics",
  computer_security: "computer science",
  conceptual_physics: "physics",
  econometrics: "economics",
  electrical_engineering: "engineering",
  elementary_mathematics: "math",
  formal_logic: "philosophy",
  global_facts: "other",
  high_school_biology: "biology",
  high_school_chemistry: "chemistry",
  high_school_computer_science: "computer science",
  high_school_european_history: "history",
  high_school_geography: "geography",
  high_school_government_and_politics: "politics",
  high_school_macroeconomics: "economics",
  high_school_mathematics: "math",
  high_school_microeconomics: "economics",
  high_school_physics: "physics",
  high_school_psychology: "psychology",
  high_school_statistics: "math",
  high_school_us_history: "history",
  high_school_world_history: "history",
  human_aging: "health",
  human_sexuality: "culture",
  international_law: "law",
  jurisprudence: "law",
  logical_fallacies: "philosophy",
  machine_learning: "computer science",
  management: "business",
  marketing: "business",
  medical_genetics: "health",
  miscellaneous: "other",
  moral_disputes: "philosophy",
  moral_scenarios: "philosophy",
  nutrition: "health",
  philosophy: "philosophy",
  prehistory: "history",
  professional_accounting: "other",
  professional_law: "law",
  professional_medicine: "health",
  professional_psychology: "psychology",
  public_relations: "politics",
  security_studies: "politics",
  sociology: "culture",
  us_foreign_policy: "politics",
  virology: "health",
  world_religions: "philosophy",
}

const CATEGORY: Record<string, string> = {
  physics: "stem",
  chemistry: "stem",
  biology: "stem",
  "computer science": "stem",
  math: "stem",
  engineering: "stem",
  history: "humanities",
  philosophy: "humanities",
  law: "humanities",
  politics: "social_sciences",
  culture: "social_sciences",
  economics: "social_sciences",
  geography: "social_sciences",
  psychology: "social_sciences",
  other: "other",
  business: "other",
  health: "other",
}

function parse(source: Source): Row[] {
  return source.content
    .split("\n")
    .filter((line) => line.trim() !== "")
    .map((line) => JSON.parse(line) as Row)
}

// format_subject(): each word gets a leading space.
function formatSubject(subject: string): string {
  return subject
    .split("_")
    .map((word) => " " + word)
    .join("")
}

// format_example() without the answer.
function formatQuestion(row: Row): string {
  let text = row.question
  row.choices.forEach((choice, position) => {
    text += "\n" + LETTERS[position] + ". " + choice
  })
  return text + "\nAnswer:"
}

export default {
  name: "MMLU zero-shot (upstream evaluate.py template)",
  transform({ sources }: { sources: Record<string, Source> }) {
    const names = Object.keys(sources).sort()
    if (names.join(",") !== "humanities,other,social_sciences,stem") {
      throw new Error("MMLU expects one source per upstream category.")
    }
    const rows = names.flatMap((name) =>
      parse(sources[name]).map((row) => {
        const subcategory = SUBCATEGORY[row.subject]
        if (!subcategory) throw new Error("Unknown MMLU subject " + row.subject)
        if (CATEGORY[subcategory] !== name) {
          throw new Error(row.subject + " is not in the " + name + " source.")
        }
        return row
      })
    )
    rows.sort((left, right) =>
      left.subject === right.subject
        ? left.index - right.index
        : left.subject < right.subject
          ? -1
          : 1
    )
    return rows.map((row) => {
      const subcategory = SUBCATEGORY[row.subject]
      if (!LETTERS.includes(row.answer)) {
        throw new Error("Invalid answer for " + row.subject + " row " + row.index)
      }
      const lookalikes = row.choices.filter((choice, position) => {
        const letter = chosenLetter(choice)
        return letter !== null && letter !== LETTERS[position]
      })
      return {
        id: "test-" + row.subject + "-" + String(row.index).padStart(4, "0"),
        groups: [row.subject, CATEGORY[subcategory]],
        prompt:
          "The following are multiple choice questions (with answers) about " +
          formatSubject(row.subject) +
          ".\n\n" +
          formatQuestion(row),
        data: {
          answer: row.answer,
          ...(lookalikes.length > 0 ? { lookalikes } : {}),
        },
      }
    })
  },
}
