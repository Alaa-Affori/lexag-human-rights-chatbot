---
name: evaluate
description: Run the 32-question test of the full chatbot and compare it with the previous run (right document, article named, citations, "not found"), plus speed, tokens and cost from LangSmith. Use before and after changing the prompt, the search or the model (A/B testing). Uses about 32 Groq requests.
disable-model-invocation: true
argument-hint: "[short label for this run, e.g. prompt-v3]"
---

# 32-question test, compared with the last run

Label: $ARGUMENTS

Rules: `answer-quality.md`, `api-limits.md`, `observability.md`.

1. **Ask first.** Tell the user this uses about **32 Groq requests** (daily limit about 100) and
   takes a few minutes. Continue only after they agree.
2. **Check the labels.** If `SYSTEM_PROMPT` changed since the last run, `PROMPT_VERSION` in
   `src/generation.py` must be changed too. Note the model, `TOP_K` and `PROMPT_VERSION`.
3. **Keep the old results.** Copy `data/eval/generation_results.json` to
   `data/eval/runs/<YYYY-MM-DD>_<prompt version>_<label>_before.json` (make the folder if needed).
   Never delete old results.
4. **Run the test** from the project folder:
   ```
   venv\Scripts\python src\evaluate_generation.py
   ```
   It saves after every question. If it stops (for example at the daily limit), report how far
   it got. Do not switch models to continue (`api-limits.md`).
5. **Compare** (no API use):
   ```
   venv\Scripts\python .claude\skills\evaluate\scripts\compare_results.py <the _before file> data\eval\generation_results.json
   ```
6. **Read the answers that changed.** The checks are automatic, so look at each changed question
   yourself. A new "could not find" can be good (an honest refusal) or bad (a missed article).
7. **Speed, tokens and cost** for this run (no API use):
   ```
   venv\Scripts\python .claude\skills\trace-report\scripts\trace_report.py --hours 2 --tag eval
   ```
8. **A/B test of two versions?** Use `src/ab_test.py` instead of steps 3-5: add the variant to
   `VARIANTS` (a new prompt goes into `PROMPTS` in `src/generation.py` as a new version), then
   `venv\Scripts\python src\ab_test.py run <variant>` for each version (about 32 requests each;
   two variants can need two days). Compare in LangSmith (Datasets & Experiments →
   `lexag-32-questions`) and locally with `compare_results.py` on the files in `data/eval/runs/`.
9. **Report** in a simple table: old vs new for each check, plus time, tokens and cost.
   Give a clear verdict: keep the change only if quality is not worse. Say how many Groq
   requests were used.
