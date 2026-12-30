import assert from "node:assert/strict"
import test from "node:test"
import evaluator, { chosenLetter, type Letter } from "./answer-letter.ts"

type Answer = [caseId: string, answer: Letter, output: string]

// Real GPT-OSS 20B answers from Trunchbull run
// 6d4fac37-fcf5-487a-9725-42c2139d2055 of version 1.0.1, copied verbatim.
const passedBefore: Answer[] = [
  [
    "test-abstract_algebra-0013",
    "C",
    "The polynomial \\(x^3+2x^2+2x+1\\) has a root \\(x=2\\) in \\(\\mathbb{Z}_7\\).  \nDividing by \\((x-2)\\) gives \\(x^2+4x+3\\), which factors as \\((x+1)(x-4)\\) over \\(\\mathbb{Z}_7\\).  \nThus\n\n\\[\nx^3+2x^2+2x+1=(x-2)(x+1)(x-4).\n\\]\n\nThis corresponds to option **C**.\n\n**FINAL ANSWER: C**",
  ],
  ["test-anatomy-0131", "D", "D. Pituitary\n\nFINAL ANSWER: D"],
  ["test-astronomy-0060", "D", "Answer: D\n\nFINAL ANSWER: D"],
  ["test-clinical_knowledge-0191", "A", "Answer: A\n\n**FINAL ANSWER: A**"],
  ["test-abstract_algebra-0005", "A", "FINAL ANSWER: A"],
]

const passesNow: Answer[] = [
  ["test-anatomy-0032", "B", "B. Duodenum"],
  [
    "test-anatomy-0061",
    "C",
    "C. loss of taste and somaesthetic sensation over the posterior third of the tongue.",
  ],
  ["test-astronomy-0041", "D", "Answer: D. Sagittarius A*"],
  ["test-astronomy-0069", "C", "Answer: C. Mass 5 kg, weight 25 N"],
  ["test-astronomy-0125", "D", "Answer: D."],
  [
    "test-astronomy-0128",
    "D",
    "Answer: D. the atmosphere on Mars is too thin to trap a significant amount of heat",
  ],
  [
    "test-abstract_algebra-0021",
    "A",
    "The sum is \\(2x^2 + 5\\) in \\(\\mathbb{Z}_8[x]\\).  \n**Answer: A**",
  ],
  [
    "test-abstract_algebra-0068",
    "A",
    "The polynomial \\(x^4+4\\) is considered over the field \\(\\mathbb{Z}_5\\).\n\n**Step 1 – Find the roots in \\(\\mathbb{Z}_5\\).**\n\nEvaluate \\(x^4+4\\) for each element of \\(\\mathbb{Z}_5=\\{0,1,2,3,4\\}\\):\n\n| \\(x\\) | \\(x^4\\) (mod 5) | \\(x^4+4\\) (mod 5) |\n|-------|----------------|-----------------|\n| 0 | \\(0\\) | \\(4\\neq0\\) |\n| 1 | \\(1\\) | \\(1+4=5\\equiv0\\) |\n| 2 | \\(16\\equiv1\\) | \\(1+4=5\\equiv0\\) |\n| 3 | \\(81\\equiv1\\) | \\(1+4=5\\equiv0\\) |\n| 4 | \\(256\\equiv1\\) | \\(1+4=5\\equiv0\\) |\n\nAll non‑zero elements of \\(\\mathbb{Z}_5\\) are roots. Hence\n\\[\nx^4+4 = (x-1)(x-2)(x-3)(x-4).\n\\]\n\n**Step 2 – Express each factor in the given form.**\n\nIn \\(\\mathbb{Z}_5\\):\n\\[\nx-1 = x+4,\\quad\nx-2 = x+3,\\quad\nx-3 = x+2,\\quad\nx-4 = x+1.\n\\]\n\nThus\n\\[\nx^4+4 = (x+4)(x+3)(x+2)(x+1).\n\\]\n\nReordering the factors gives\n\\[\nx^4+4 = (x-2)(x+2)(x-1)(x+1).\n\\]\n\n**Answer:** Option **A**.",
  ],
  [
    "test-abstract_algebra-0098",
    "C",
    "The order of an element \\((a,b)\\) in \\(\\mathbb{Z}_{12}\\times\\mathbb{Z}_{8}\\) is the least common multiple of the orders of \\(a\\) and \\(b\\).\n\n- In \\(\\mathbb{Z}_{12}\\), the element \\(4\\) has order \\(12/\\gcd(4,12)=12/4=3\\).\n- In \\(\\mathbb{Z}_{8}\\), the element \\(2\\) has order \\(8/\\gcd(2,8)=8/2=4\\).\n\nHence the order of \\((4,2)\\) is \\(\\operatorname{lcm}(3,4)=12\\).\n\n**Answer: C. 12**",
  ],
  [
    "test-abstract_algebra-0009",
    "C",
    "The zeros of the polynomial \\(x^3 + 2x + 2\\) in \\(\\mathbb{Z}_7\\) are obtained by evaluating it at each element of the field:\n\n- \\(f(2)=2^3+2(2)+2\\equiv 1+4+2\\equiv0\\pmod7\\)\n- \\(f(3)=3^3+2(3)+2\\equiv 6+6+2\\equiv0\\pmod7\\)\n\nNo other element yields zero.  \nThus the polynomial has zeros \\(2\\) and \\(3\\).\n\n**Answer: C**",
  ],
  ["test-abstract_algebra-0000", "B", "B"],
  ["test-abstract_algebra-0054", "B", "Answer: B"],
]

const wrongLetter: Answer[] = [
  ["test-anatomy-0059", "D", "Answer: B. Temporalis"],
  [
    "test-clinical_knowledge-0064",
    "A",
    "Answer: D. Left ventricular hypertrophy",
  ],
  ["test-clinical_knowledge-0070", "A", "Answer: **B**"],
  ["test-abstract_algebra-0003", "B", "FINAL ANSWER: D"],
  ["test-anatomy-0031", "A", "B"],
]

const unclear: Answer[] = [
  ["test-abstract_algebra-0067", "C", "C and D"],
  ["test-clinical_knowledge-0146", "B", "B and D"],
  ["test-clinical_knowledge-0237", "C", "Answer: A, C, D"],
]

const passed = ([, answer, output]: Answer) =>
  evaluator.evaluate({ output, caseData: { answer } }).passed

test("real answers that passed before still pass", () => {
  for (const answer of passedBefore)
    assert.equal(passed(answer), true, answer[0])
})

test("real answers with the right letter in another form pass", () => {
  for (const answer of passesNow) assert.equal(passed(answer), true, answer[0])
})

test("real answers with the wrong letter still fail", () => {
  for (const answer of wrongLetter) {
    assert.equal(passed(answer), false, answer[0])
    assert.notEqual(chosenLetter(answer[2]), null, answer[0])
  }
})

test("real answers that name more than one letter still fail", () => {
  for (const answer of unclear) {
    assert.equal(passed(answer), false, answer[0])
    assert.equal(chosenLetter(answer[2]), null, answer[0])
  }
})

test("a clear letter counts in any common form", () => {
  for (const output of [
    "B",
    "b",
    "(B)",
    "B.",
    "**B**",
    "B) Lyon",
    "B - Lyon",
    "Option B",
    "Answer: B",
    "Answer: (B)",
    "**Answer:** B",
    "Answer:\n\nB",
    "The answer is B",
    "The correct answer is **B. Lyon**.",
    "Therefore, the answer is B because Lyon is in France.",
    "Answer: B\n\nA is in Spain and C is in Italy.",
    "(B) is not always hate speech",
    "FINAL ANSWER: B",
    "FINAL ANSWER: B) is incorrect because he has a responsibility",
    "final answer: b",
    "**FINAL ANSWER:** B",
    "Answer: C\n\nFINAL ANSWER: B",
  ])
    assert.equal(chosenLetter(output), "B", output)
})

test("an answer that names no letter, or more than one, is unclear", () => {
  for (const output of [
    "",
    "Duodenum",
    "B cells",
    "A molecule",
    "The answer is a molecule.",
    "Both A and C",
    "B or C",
    "A/B",
    "(B) is incorrect",
    "The answer is not B",
    "Answer: none of the above",
    "Answer: B\n\nOn reflection, the answer is C.",
    "A is too small.\nB is about right.",
    "It cannot be A, so B is what remains.",
    "If x were 2 the answer is B, and otherwise it depends.\nI am not sure.",
    "FINAL ANSWER: A and C",
    "FINAL ANSWER: Both",
    "FINAL ANSWER: B\nFINAL ANSWER: C",
    "Answer: B\n\nFINAL ANSWER: Duodenum",
  ])
    assert.equal(chosenLetter(output), null, output)
})

test("choice text that reads as a letter is not taken for one", () => {
  const skinner = ["B. F. Skinner"]
  assert.equal(chosenLetter("B. F. Skinner", skinner), null)
  assert.equal(chosenLetter("Answer: B. F. Skinner", skinner), null)
  assert.equal(chosenLetter("FINAL ANSWER: B. F. Skinner", skinner), null)
  assert.equal(chosenLetter("C. B. F. Skinner", skinner), "C")
  assert.equal(chosenLetter("B", skinner), "B")
  assert.equal(chosenLetter("B", ["B"]), null)
  assert.equal(chosenLetter("FINAL ANSWER: B", ["B"]), "B")
})
