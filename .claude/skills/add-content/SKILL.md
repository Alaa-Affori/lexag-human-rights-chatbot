---
name: add-content
description: Safely add a start-page quote or an example question to app/content.py. Quotes are checked word for word against the data, and every question is tested through the chatbot first. Use when the user wants to add or change quotes or example questions. Uses 1 Groq request per item.
argument-hint: "quote <text> | question <text>"
---

# Add a quote or an example question

Request: $ARGUMENTS

Rules: `answer-quality.md` (never write a quote from memory) and `api-limits.md`.
The checker script is `.claude/skills/add-content/scripts/check_content.py`; run it from the
project folder with `venv\Scripts\python`.

## A. Add a quote

1. Find where the sentence is in the data (no API use):
   `check_content.py find "<part of the sentence>"`
   Note the `doc_id`, the title and the **data article label**. It can differ from the usual
   number: UDHR Article 1 is labelled `"Article I"`.
2. Check the exact quote word for word:
   `check_content.py quote --doc <doc_id> --article "<data label>" --text "<quote>"`
   If it fails, copy the wording from the article text it prints. Never "fix" the quote from memory.
3. Write the "Ask about this article" question the way `quote_question()` in `app/content.py`
   builds it: `What does <Article N> of the <title> say about <topic>?`. Pick a short `topic`.
   A question without a topic finds the wrong article.
4. Test it (1 Groq request):
   `check_content.py question --doc <doc_id> --article "<data label>" --text "<that question>"`
5. Only if steps 2 and 4 pass, add an entry to `QUOTES` in `app/content.py` with `text`,
   `doc_id`, `title`, `article` (shown on the page), `data_article` (label in the data) and `topic`.

## B. Add an example question

1. Decide which document (and article, if known) should answer it. Use `find` to get the `doc_id`.
2. Test it (1 Groq request):
   `check_content.py question --doc <doc_id> [--article "<data label>"] --text "<question>"`
3. Only if it passes, add it to `EXAMPLES` in `app/content.py`. Keep the list varied and the
   number divisible by 4 (4 are shown at a time).

## After adding

- Report what passed, what failed and why, and how many Groq requests were used.
- If the app is running, tell the user to press F5 to see the change.
