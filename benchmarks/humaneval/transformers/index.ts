// HumanEval transformer: one case per task, prompted as EvalPlus prompts a
// chat model.
//
// evalplus.codegen passes `task["prompt"].strip() + "\n"` to the model, and
// OpenAIChatDecoder.codegen (evalplus/provider/openai.py at 26d6d00) sends
// one user message: the instruction prefix from codegen.py, then the
// stripped prompt in a Python code block. The source is data/prompts.jsonl,
// built from the HumanEvalPlus v0.1.10 release by tools/build_prompts.py.
// The grader looks the task up by its id.

type Row = { task_id: string; entry_point: string; prompt: string }

type Source = { path: string; content: string; sha256: string }

const INSTRUCTION_PREFIX =
  "Please provide a self-contained Python script that solves the following problem in a markdown code block:"

export default {
  name: "HumanEval+ prompts (EvalPlus chat prompt)",
  transform({ sources }: { sources: Record<string, Source> }) {
    if (!sources.prompts || Object.keys(sources).length !== 1) {
      throw new Error("HumanEval expects exactly one source: prompts.")
    }
    const rows = sources.prompts.content
      .split("\n")
      .filter((line) => line.trim() !== "")
      .map((line) => JSON.parse(line) as Row)
    const ids = new Set<string>()
    return rows.map((row) => {
      const match = /^HumanEval\/(\d+)$/.exec(row.task_id)
      if (!match || ids.has(row.task_id)) {
        throw new Error("Invalid or duplicate HumanEval task id " + row.task_id)
      }
      ids.add(row.task_id)
      return {
        id: "humaneval-" + match[1].padStart(3, "0"),
        prompt:
          INSTRUCTION_PREFIX + "\n```python\n" + row.prompt.trim() + "\n```",
        data: { taskId: row.task_id },
      }
    })
  },
}
