# Answer quality

Lexag must be trustworthy: every answer comes only from the documents, with a citation.

- The chatbot answers only from the retrieved articles and cites them as `[1]`, `[2]`...
  If no article answers the question, it says "I could not find this in the documents I have."
- Before changing the system prompt (`src/generation.py`), the search (`src/retrieval.py`,
  `src/embedding.py`, `src/chunking.py`) or the model: run the 32-question test
  (`src/evaluate_generation.py`) and keep the results. Run it again after the change and
  compare: right document given, article named, citations, "not found" answers.
  Keep the change only if it is better, and report the numbers before and after.
- Quotes shown on the page (`app/content.py`) are copied word for word from
  `data/chunks/chunks_article.json`, and their document and article are checked there.
  Never write or paraphrase a quote from memory.
- A new example question is added only after running it through the chatbot and seeing an
  answer that cites the right document and article.
- When an answer is wrong, report it plainly, even if it is not part of the current task.
