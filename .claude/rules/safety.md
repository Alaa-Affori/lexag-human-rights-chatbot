# Safety: secrets and data

## Secrets
- `.env` holds the secret keys (`GROQ_API_KEY`, `LANGSMITH_API_KEY`) and the LangSmith settings.
  Never print, copy or summarise the key values, not even part of them.
- Read `.env` only when the user asks, and only to check it: which settings exist, whether a key
  looks complete (start, length, no spaces). Show only yes/no answers, lengths and the
  non-secret settings (project name, endpoint).
- Change `.env` only when the user asks, and only the non-secret lines. The user pastes keys
  themselves.
- To check that the Groq key works, run `src/test_groq.py`, which never prints it.
- Never write an API key or password in code, notes or commands. Code reads keys from `.env`
  with `python-dotenv`.
- Never send the user's name, email or other personal information to outside websites or APIs.

## Data
- Never change `data/scraped/raw_pages.json`. It is the original download and cannot easily
  be made again.
- Never edit data files by hand. Change the script that makes them, then run it again.
- Data is made in this order, each step by its own script:
  `data/raw` → `data/scraped` (scraping.py) → `data/processed` (clean_data.py) →
  `data/chunks` (chunking.py) → `data/vectorstore` (embedding.py).
  After changing one step, run every later step again.
- Before deleting or overwriting any file, look at what is in it and say what will be lost.
