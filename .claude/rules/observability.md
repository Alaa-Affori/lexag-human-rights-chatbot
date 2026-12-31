# Observability (LangSmith tracing)

Every answer is traced in LangSmith (project `lexag`). Traces must stay clean, labelled and safe,
so versions can be compared (A/B testing).

- When `SYSTEM_PROMPT` in `src/generation.py` changes, also change `PROMPT_VERSION`
  (`v2` → `v3`...). Otherwise two different prompts are mixed under one label.
- Every trace must say where it came from:
  - the web app: tag `app` (with `thread_id` and `turn`, already in `app/app.py`)
  - test runs: tag `eval`
  - one-off questions (the `/ask` skill): tag `ask`
  Use `langsmith.tracing_context(tags=[...], metadata={...})` around the `answer()` call.
- Never send the Groq client, the vector store, keys or other objects to LangSmith. A new traced
  function uses `process_inputs` to keep only plain values (question, settings, results).
- Traces hold questions, articles and answers. The treaty texts are public, but do not add users'
  personal information (names, emails) to traces or labels.
- The account is on the `aws` LangSmith server (`LANGSMITH_ENDPOINT` in `.env`). A 403 error
  usually means the wrong server address, not a wrong key.
- Tracing must never break the chatbot: if LangSmith fails, the answer still has to work.
