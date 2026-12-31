# Lexag – human rights RAG chatbot

Lexag answers questions about international human rights law **only from treaty and
declaration texts**, and cites the exact document and article for every claim.
It is an internship project (RAG = retrieval-augmented generation).

## How it works

1. **Data**: 157 documents from the University of Minnesota Human Rights Library.
2. **Chunks**: each document is split by article (method C, `C_article`): 5,859 chunks.
3. **Search**: chunks are embedded with `BAAI/bge-small-en-v1.5` (runs locally) and stored in
   Chroma (`data/vectorstore/`). A question finds the top 5 articles; a hit that is only part
   of a long article is expanded to the whole article.
4. **Answer**: Groq model `openai/gpt-oss-120b` (temperature 0.2) writes the answer using only
   those 5 articles and cites them as `[1]`, `[2]`... If none fits, it says
   "I could not find this in the documents I have."
5. **Web page**: Streamlit app in `app/`.

## Project map

| Path | What it is |
|---|---|
| `src/scraping.py` | Downloads the pages listed in `data/raw/human_rights_links.csv` |
| `src/cleaning.py`, `src/clean_data.py` | Clean the text and remove near-duplicate documents |
| `src/chunking.py` | Splits documents (methods A fixed, B recursive, C by article) |
| `src/embedding.py` | Builds the Chroma vector store |
| `src/retrieval.py` | `retrieve()`: search + whole-article expansion |
| `src/generation.py` | `answer()`: the system prompt and the Groq call |
| `src/evaluate_retrieval.py`, `src/evaluate_generation.py` | Tests on the 32 hand-written questions |
| `src/ab_test.py` | A/B testing: runs the 32 questions for one variant as a LangSmith experiment |
| `src/judge_eval.py` | Final evaluation: 114 questions, LLM judge (`qwen/qwen3.8-27b`), A/B of prompt v2 vs v3; results in `data/eval/final/` |
| `src/generate_questions.py` | Made the 114-question test set (`data/eval/generated_questions.json`) |
| `src/test_groq.py` | Checks that the Groq key works |
| `app/app.py` | The Streamlit page |
| `app/content.py` | Start-page quotes and example questions |
| `app/assets/` | Logo SVGs (wordmark, favicon, avatar; light and dark) |
| `app/static/fonts/` | Inter and Source Serif 4 (self-hosted, OFL licence) |
| `.streamlit/config.toml` | Theme: colours, fonts, sidebar |

Data flows: `data/raw` → `data/scraped` → `data/processed` → `data/chunks` → `data/vectorstore`.

## Commands

Run everything from the project folder with the project's virtual environment (Python 3.11, Windows).

```
venv\Scripts\streamlit run app\app.py          # the web app, http://localhost:8501
venv\Scripts\python src\generation.py          # ask one question in the terminal
venv\Scripts\python src\evaluate_generation.py # 32-question test (uses ~32 Groq requests)
venv\Scripts\python src\evaluate_generation.py --rescore   # re-check saved answers, no API calls
venv\Scripts\python src\embedding.py C_article # rebuild the vector store (slow)
venv\Scripts\python src\ab_test.py list         # A/B variants; `run <variant>` uses ~32 Groq requests
venv\Scripts\python src\judge_eval.py status     # final evaluation: progress; see the file for all commands
```

## Observability (LangSmith)

Every answer is traced in LangSmith, project `lexag`, when `.env` has `LANGSMITH_TRACING=true`.
`.env` also holds `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT` and `LANGSMITH_ENDPOINT`. The account
is on the `aws` server, so the endpoint is `https://aws.api.smith.langchain.com`; the default US
address answers 403.

- One trace per answer: `Lexag answer` → `Search articles` (retriever) + `Groq chat` (llm:
  input / output / reasoning tokens, Groq timing, cost estimate).
- Labels on every trace: `prompt_version` (constant `PROMPT_VERSION` in `generation.py`: change it
  when the system prompt changes), `model`, `top_k`.
- From the web app: tag `app`, and `thread_id` per conversation plus `turn`, so LangSmith's
  Threads view groups one conversation.
- The Groq client and the vector store are never sent: `process_inputs` keeps only the question
  and settings.
- Free plan: no team members. Share single traces with the Share button.
- A/B testing: `src/ab_test.py`. The 32 questions are the LangSmith dataset `lexag-32-questions`;
  each variant run (prompt version, k, model, temperature in `VARIANTS`) is one experiment.
  Compare them in LangSmith: Datasets & Experiments. A local copy goes to `data/eval/runs/`.
  Prompts live in `PROMPTS` in `generation.py`: add a new version, never edit an old one.

## Rules

The rules are in `.claude/rules/`, one file per topic. Claude reads them automatically.

| File | About |
|---|---|
| `safety.md` | Secrets (`.env`, API keys) and protecting the data |
| `answer-quality.md` | Answers only from the documents; test before and after changes |
| `api-limits.md` | Groq free plan limits and how to save requests |
| `ui-style.md` | Colours, fonts, logo and CSS rules (only when working in `app/` or `.streamlit/`) |
| `observability.md` | LangSmith: prompt versions, tags (`app` / `eval` / `ask`), nothing secret in traces |
| `working-style.md` | Simple English, one step at a time, commit/push only with `/push`, no Claude attribution |

`.claude/settings.json` turns off Claude's co-author lines on commits and pull requests.

## Skills

Recipes in `.claude/skills/`, started by typing `/name`. Skills marked "user only" never start
on their own.

| Skill | What it does | Groq requests |
|---|---|---|
| `/run-app` | Start the web app and open the browser | 0 |
| `/ask <question>` | One question in the terminal, with checks | 1 |
| `/add-content` | Add a start-page quote or example question, checked and tested first | 1 per item |
| `/trace-report` | LangSmith summary: speed, tokens, cost, errors, per prompt version | 0 |
| `/progress-report` | A simple progress message for the mentor | 0 |
| `/evaluate` (user only) | 32-question test, compared with the previous run (A/B) | ~32 |
| `/final-eval` (user only) | 114 questions with an LLM judge, over several days (not built yet) | ~100/day |
| `/push` (user only) | Commit and push under the user's name only, after checks | 0 |

## Things we learned

- UDHR Article 1 is labelled `"Article I"` in the data (the source website's label).
- Search works by meaning, not by number: "What does Article 5 say?" often finds the wrong
  article. Add the topic: "What does Article 5 ... say about torture?"
- Some well-known articles are missed in multi-topic questions (UDHR Article 5 on torture), and
  the model may then wrongly say the article does not exist.
- The font family is called `SourceSerif` in the config: a CSS font name with a bare number
  ("Source Serif 4") does not load.
- `data/vectorstore/` (about 254 MB) is not in git; rebuild it with `src/embedding.py`.

- A new question sent while one is being answered stops the first run in Streamlit. The app
  now answers every waiting question in order (fixed 2026-12-27).

## Still to do

- A/B test done (2026-12-28, 30 of the 114 questions): prompt v3 (politely refuses off-topic
  questions) beat v2: polite refusals 0/15 -> 10/15, in-scope scores about the same.
  The chatbot now uses v3. Code adds a "Sources cited" line naming the cited articles
  (the model itself named the article in only 3-5 of 15 answers).
- Final evaluation done (2026-12-29): all 114 questions answered with v3 and judged (`j2`);
  report in `data/eval/final/report.md`; experiments `final-v2`, `final-v3` in LangSmith.
  Charts for the presentation are in `data/eval/final/charts/` (2026-12-30).
