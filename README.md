# Lexag – your human rights chatbot assistant

Lexag answers questions about **international human rights law** using only the texts of
treaties and declarations. Every answer cites the **exact document and article** it comes from.
If the documents don't answer the question, Lexag says so instead of guessing.

It is a **RAG** (retrieval-augmented generation) chatbot: it first searches the documents for the
right articles, then a language model writes the answer from those articles only.

> Example: *"What rights do refugees have to work?"* → an answer built from the Refugee Convention,
> with citations like `[1]` and a line such as
> `Sources cited: [1] Article 17, Convention relating to the Status of Refugees`.

## How it works

| Step | What happens | Tools |
|---|---|---|
| 1. Data | 164 pages downloaded from the University of Minnesota Human Rights Library, cleaned, 7 duplicates removed → **157 documents** | LangChain `WebBaseLoader`, pandas, regex |
| 2. Chunks | Each document split **by article** (one legal rule = one chunk) → **5,859 chunks**. Chosen after testing 3 methods (fixed size, recursive, by article) | LangChain text splitters, regex |
| 3. Search | Search **by meaning**: each chunk becomes 384 numbers. A question finds the **top 5 articles**; a part of a long article is expanded to the whole article | `BAAI/bge-small-en-v1.5` (runs locally), Chroma |
| 4. Answer | The model answers **only** from the 5 articles, cites them `[1]`, `[2]`…, and politely refuses questions outside human rights (prompt v3). Code adds a "Sources cited" line | `openai/gpt-oss-120b` on Groq, temperature 0.2 |
| 5. Web app | A chat page in the Lexag colours | Streamlit |
| 6. Tracing | Every answer is traced: search step, model step, tokens, time, cost | LangSmith |
| 7. Evaluation | 114 test questions scored by an LLM judge, plus an A/B test of prompt v2 vs v3 | `qwen/qwen3.8-27b` as judge, LangSmith experiments |

### Why RAG and not fine-tuning?
- **It shows its sources**: every answer points to a real treaty and article that can be checked.
- **Easy to update**: a new treaty is added to the database; the model is not retrained.
- **No training needed**: no thousands of training examples, no expensive GPUs.
- **Fewer invented facts**: the model may answer only from what the search found.

## Results

Final evaluation of prompt v3 on **114 questions** (99 about human rights, 15 off-topic).
Full report: [`data/eval/final/report.md`](data/eval/final/report.md).

| Result | Value |
|---|---|
| Perfect score on all 6 judge criteria | **93 / 99** answers |
| Average judge score (faithfulness, correctness, relevance, citations, scope, clarity) | **4.86 – 5.00** out of 5 |
| Right document among the 5 sources | **96 / 99** |
| Citations that point to a real source | **99 / 99** |
| Article named (model + "Sources cited" line) | **94 / 99** |
| Off-topic questions answered | **0 / 15** (10 polite refusals, 5 "I could not find this") |
| Time per answer (median) | **0.77 s** |
| Cost (at Groq's prices) | about **$0.57 per 1,000 answers** |

A/B test (30 questions): prompt v3 raised polite refusals of off-topic questions from
**0 to 10 of 15**, while human rights answers stayed at the same level.

## Run it yourself

Needs **Python 3.11** (tested on Windows).

```
git clone https://github.com/Alaa-Affori/lexag-human-rights-chatbot.git
cd lexag-human-rights-chatbot
python -m venv venv
venv\Scripts\pip install -r requirements.txt
```

**1. Add your keys.** Create a file named `.env` in the project folder:

```
GROQ_API_KEY=your_groq_key
LANGSMITH_API_KEY=your_langsmith_key      # optional, for tracing
LANGSMITH_TRACING=true                    # optional
LANGSMITH_PROJECT=lexag                   # optional
LANGSMITH_ENDPOINT=https://api.smith.langchain.com   # use your account's server address
```

A free Groq key comes from [console.groq.com](https://console.groq.com). `.env` is in
`.gitignore`, so it is never committed. Check the Groq key with `venv\Scripts\python src\test_groq.py`.

**2. Build the search database** (once; it is not in git because it is about 254 MB):

```
venv\Scripts\python src\embedding.py C_article
```

**3. Start the app:**

```
venv\Scripts\streamlit run app\app.py
```

Then open http://localhost:8501. The first question takes a few seconds longer while the search
model loads.

Other commands:

```
venv\Scripts\python src\generation.py            # ask one question in the terminal
venv\Scripts\python src\evaluate_generation.py   # 32-question test (about 32 Groq requests)
venv\Scripts\python src\judge_eval.py status     # final evaluation progress
```

**Groq free plan:** about 100 answers per day for `gpt-oss-120b`.

## Project structure

```
app/                 Streamlit web app (app.py, start-page content, logos, fonts)
src/
  scraping.py        download the pages listed in data/raw/human_rights_links.csv
  cleaning.py        text cleaning rules
  clean_data.py      clean the pages and remove duplicates
  chunking.py        split documents (A fixed, B recursive, C by article)
  embedding.py       build the Chroma vector store
  retrieval.py       search + whole-article expansion
  generation.py      system prompts (v1, v2, v3) and the Groq call
  evaluate_retrieval.py, evaluate_generation.py   tests on 32 hand-written questions
  generate_questions.py   made the 114-question test set
  ab_test.py         A/B tests as LangSmith experiments
  judge_eval.py      final evaluation with the LLM judge
  test_groq.py       check that the Groq key works
data/
  raw/ → scraped/ → processed/ → chunks/ → vectorstore/   (each made by its own script)
  eval/              test questions, results, final report and charts
  reports/           list of removed duplicates
.streamlit/          app theme
CLAUDE.md, .claude/  project notes, rules and skills for the coding assistant
```

## Limits and next steps

- Search works by meaning, not by number: *"What does Article 5 say?"* can find the wrong
  article. Adding the topic (*"…about torture"*) fixes it. A next step is **hybrid search**
  (meaning + exact words).
- Each answer uses only the current question, not the earlier chat messages.
- Only one embedding model and one answer model were used; comparing others is a next step.
- The 114 test questions were generated by an AI model from the documents and checked by an
  AI judge; a human review of a sample would make the results stronger.

## Source

Documents from the **University of Minnesota Human Rights Library**. Fonts Inter and
Source Serif 4 are used under the SIL Open Font License (see `app/static/fonts/`).

Internship project by [Alaa-Affori](https://github.com/Alaa-Affori).
