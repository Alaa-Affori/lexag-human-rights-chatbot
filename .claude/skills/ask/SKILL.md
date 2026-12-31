---
name: ask
description: Ask Lexag one question in the terminal and check the answer (citations, sources, "not found"). Use when the user wants to test or demo a single question. Uses 1 Groq request.
argument-hint: "<question>"
---

# Ask one question

Question: $ARGUMENTS

1. If no question was given, ask the user for one.
2. Tell the user this uses **1 Groq request** (limit about 100 per day).
3. Run from the project folder:
   ```
   venv\Scripts\python .claude\skills\ask\scripts\ask.py "<question>"
   ```
   The first run takes about 10 seconds while the search model loads.
4. Show the user, in simple English:
   - the answer,
   - which sources were cited (marked `*`) and which were only given to the model,
   - the checks: citations present, citations valid, article named, "could not find".
5. Read the answer yourself and say plainly whether it looks right: does the cited article really
   say this? If something is wrong or missing (for example the right article was not found),
   say so (rule: `answer-quality.md`).
6. The question is traced in LangSmith with the tag `ask`.
