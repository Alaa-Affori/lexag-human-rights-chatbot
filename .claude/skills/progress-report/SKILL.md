---
name: progress-report
description: Write a short, simple progress message about Lexag for the user's mentor - what is done, real results, problems and next steps. Use when the user asks for a progress update, a status message or a summary for the mentor. Uses no Groq requests.
argument-hint: "[what the message is for, e.g. weekly update]"
---

# Progress message for the mentor

Purpose: $ARGUMENTS

1. **Collect facts** (read only, no API use):
   - `CLAUDE.md`: "Still to do" and "Things we learned",
   - `git log --oneline -10` and `git status --short`: what is committed and what is not,
   - the latest test results: count the checks in `data/eval/generation_results.json`
     (right document, article named, citations, "not found"),
   - usage from LangSmith:
     `venv\Scripts\python .claude\skills\trace-report\scripts\trace_report.py --hours 168`,
   - what was done in this conversation.
2. **Write the message** in simple English, short enough to read in one minute:
   - **Done:** 3-6 bullet points, newest first,
   - **Results:** real numbers only (for example "article named in 19/26 answers"),
   - **Problems / open questions:** honest, including known wrong answers,
   - **Next steps:** 1-3 bullet points,
   - optional: one question for the mentor.
3. Do not claim anything that was not tested. Write "not tested yet" where that is true.
4. Show the message to the user to copy. Do not send it anywhere.
