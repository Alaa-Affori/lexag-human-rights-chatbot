---
name: final-eval
description: The mentor's final step - evaluate Lexag on the 114 generated questions with an LLM judge, spread over several days because of the Groq daily limit. Use only when the user starts the final evaluation.
disable-model-invocation: true
---

# Final evaluation: 114 questions with an LLM judge

**Status: the script is not built yet.** The first time this skill runs, build it with the
user, step by step, before running anything.

Rules: `answer-quality.md`, `api-limits.md`, `observability.md`.

## What it must do

- **Input:** `data/eval/generated_questions.json`: 99 questions about real articles (each with
  the expected document, article and an `answer_quote`) plus 15 off-topic questions that the
  documents cannot answer.
- **For each question:** run `answer()` (traced with tag `eval` and the question id), then
  automatic checks (right document retrieved, cited, article named, "could not find" on
  off-topic questions).
- **LLM judge:** a model grades each answer against the article text and the `answer_quote`:
  correct / partly correct / wrong, plus "uses only the sources" (no outside facts). The judge
  should be a **different model** from the chatbot, so the chatbot does not grade itself.
  Agree on the judge model with the user (check its Groq limits first).
- **Daily parts:** save after every question and continue where it stopped the next day.
  Stop cleanly at the daily limit. About 114 chatbot requests + 114 judge requests in total.
- **Report:** scores for answerable vs off-topic questions, a list of wrong answers with the
  reason, and speed, tokens and cost from `/trace-report --tag eval`.

## Each time the skill runs

1. Tell the user how many questions are done and how many requests the next part will use.
   Ask before starting.
2. Run the next part, then report progress, problems and the requests used.
3. When all 114 are done, write the final report in simple English for the mentor.
