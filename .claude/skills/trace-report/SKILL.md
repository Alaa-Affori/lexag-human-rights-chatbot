---
name: trace-report
description: Summarise recent Lexag traces from LangSmith - number of answers, time per answer, input/output/reasoning tokens, estimated cost and errors, grouped by prompt version and model. Use when the user asks about usage, speed, tokens, cost or errors, or wants numbers for the mentor or the presentation. Uses no Groq requests.
argument-hint: "[hours] [app|eval|ask|all]"
---

# Trace report

Request: $ARGUMENTS

1. Choose the time range (default 24 hours) and the tag (default `all`) from the request:
   `app` = the web app, `eval` = test runs, `ask` = single test questions.
2. Run from the project folder:
   ```
   venv\Scripts\python .claude\skills\trace-report\scripts\trace_report.py --hours <h> --tag <tag>
   ```
3. Explain the numbers simply:
   - **time per answer**: how long a user waits (the first answer after a restart is slower,
     because the search model loads),
   - **input tokens**: mostly the 5 articles sent to the model,
   - **output tokens**: the answer, including the model's hidden **reasoning**,
   - **cost**: LangSmith's estimate at paid prices. Lexag runs on Groq's free plan, so the real
     cost is $0,
   - **errors**: show them and suggest a likely cause (for example the daily Groq limit).
4. If there are two or more prompt versions or models, compare them side by side: which is
   faster, cheaper, fewer errors. Remind the user that quality must be checked with the
   `/evaluate` test, not only with speed and cost.
5. If the script fails with 403, check `LANGSMITH_ENDPOINT` (rule: `observability.md`).
