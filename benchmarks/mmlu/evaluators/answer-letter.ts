// Reads which of A, B, C and D an answer chooses, or null when it does not
// clearly choose one. README.md states the rule.

export type Letter = "A" | "B" | "C" | "D"

type CaseData = {
  answer: Letter
  // Choice texts that read as another choice's letter, such as "B. F. Skinner".
  lookalikes?: string[]
}

type Reading = Letter | "unclear" | null

const LABEL = /^[\s("'[<]*([a-d])(?![\p{L}\p{N}'’])(["'>]*[)\]]*)(.*)$/iu
const LEAD =
  /^(?:(?:so|thus|therefore|hence),?\s+)?(?:the\s+)?(?:(?:correct|right|best|final)\s+)?(?:answer|option|choice)\s*(?:is\b\s*:?|:)\s*(.*)$/i
const NAMED_ANSWER = /\banswer\s*(?:is\b\s*:?|:)\s*(.*)/gi
const FINAL_ANSWER = /final answer[ \t]*:[ \t]*(.*)/gi
const OPTION = /^(?:option|choice)\s+/i
// "B and C", "B, C" and "B/C", but not the article in "D. And a third party".
const SECOND_LETTER =
  /^[.\s]*(?:[,;/&+]\s*(?:and\b|or\b)?|and\b|or\b|AND\b|OR\b)[\s("'[<]*(?:[A-D](?![\p{L}\p{N}'’])|[a-d](?=[^\p{L}\p{N}\s]|\s*$))/u

// "(B) is wrong" names a choice without choosing it.
const DENIED =
  /^\s+(?:is|are)\s+(?:not\s+(?:the\s+)?(?:correct|right|best|answer)|incorrect|wrong|false)\b/i

const plain = (text: string) =>
  text
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim()

// The letter that starts the text, when it stands as a label: alone, before
// "because", or before the text of its choice, as in "B. Lyon" or "(B) Lyon".
// "B cells" and "A molecule" are not labels.
function label(given: string, lookalikes: string[], isFinal = false): Reading {
  const text = given.replace(OPTION, "")
  const match = LABEL.exec(text)
  if (!match) return null
  const [, letter, closing, rest] = match as unknown as string[]
  const isLookalike = lookalikes
    .map(plain)
    .some(
      (choice) =>
        plain(text) === choice ||
        (choice.includes(" ") && plain(text).startsWith(choice + " "))
    )
  if (isLookalike || SECOND_LETTER.test(rest!)) return "unclear"
  const stands =
    rest!.trim() === "" ||
    (/[)\]]/.test(closing!) && (isFinal || !DENIED.test(rest!))) ||
    /^(?:[.:]|\s+[-–—(])/.test(rest!) ||
    /^,?\s+(?:because|since)\b/i.test(rest!)
  return stands ? (letter!.toUpperCase() as Letter) : null
}

function agreed(readings: Reading[]): Letter | null {
  const letters = new Set(readings.filter((reading) => reading !== null))
  const [letter] = letters
  return letters.size === 1 && letter !== "unclear" ? letter! : null
}

export function chosenLetter(
  output: string,
  lookalikes: string[] = []
): Letter | null {
  const text = output
    .normalize("NFKC")
    .replace(/[*_`]/g, "")
    // An answer on the line below its heading, when that line ends the output.
    .replace(/(answer[ \t]*:)\s*\n\s*([^\n]+)\s*$/i, "$1 $2")
  const finals = [...text.matchAll(FINAL_ANSWER)]
  if (finals.length > 0) {
    // The prompt asks for a letter here, so a lone one is never choice text.
    const names = lookalikes.filter((choice) => plain(choice).includes(" "))
    return agreed(finals.map((match) => label(match[1]!, names, true)))
  }

  const lines = text
    .split("\n")
    .map((line) => line.replace(/^[\s#>-]+/, "").trim())
    .filter((line) => line !== "")
  const stated = (line: string | undefined) => {
    const lead = LEAD.exec(line ?? "")
    return lead ? label(lead[1]!, lookalikes) : null
  }
  const readings = [stated(lines[0]), stated(lines.at(-1))]
  if (lines.length === 1 && !LEAD.test(lines[0]!)) {
    readings.push(label(lines[0]!, lookalikes))
  }
  // Another answer named along the way leaves the choice unclear.
  const named = [...text.matchAll(NAMED_ANSWER)].map((match) =>
    label(match[1]!, lookalikes)
  )
  return agreed(readings) && agreed([...readings, ...named])
}

export default {
  evaluate({ output, caseData }: { output: string; caseData: CaseData }) {
    const letter = chosenLetter(output, caseData.lookalikes)
    const passed = letter === caseData.answer
    return {
      passed,
      score: passed ? 1 : 0,
      message: passed
        ? null
        : letter
          ? `Chose ${letter}; the answer is ${caseData.answer}.`
          : "The output does not clearly choose one letter.",
      details: { letter },
    }
  },
}
