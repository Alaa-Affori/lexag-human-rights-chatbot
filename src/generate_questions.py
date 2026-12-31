"""Make a bigger test set: an LLM writes one question for each of ~100 random articles.

How it works:
  1. Pick random documents and one article from each (fixed seed, so the same each run).
     Treaty paperwork articles (ratification, signature, entry into force...) are skipped.
  2. Send 5 articles per request to a Groq model. For each article it writes a question a
     normal person might ask, and copies the sentence that answers it (answer_quote).
  3. Keep a question only if its answer_quote really appears in the article.
  4. Add hand-written off-topic questions the documents cannot answer.

The question writer is a DIFFERENT model from the chatbot's model, so the chatbot is not
tested on questions written by itself, and the chatbot's daily limit is not used up.

Run from the project folder (saves after every batch; run again to continue):
    venv\\Scripts\\python src\\generate_questions.py
Output: data/eval/generated_questions.json (same format as retrieval_questions.json)
"""
import json
import random
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

from groq import RateLimitError

from generation import get_client

ROOT = Path(__file__).resolve().parent.parent
CHUNKS_FILE = ROOT / "data" / "chunks" / "chunks_article.json"
OUT_FILE = ROOT / "data" / "eval" / "generated_questions.json"

GEN_MODEL = "qwen/qwen3.8-27b"  # writes the questions (not the chatbot's model)
N_ARTICLES = 100
BATCH_SIZE = 5                  # articles per request
SEED = 42
MIN_CHARS, MAX_CHARS = 200, 3000  # skip tiny articles; cut very long ones
PAUSE_SECONDS = 60  # free plan allows ~1000 output tokens per minute for this model

PROMPT = """Below are {n} numbered articles from international human rights and law documents.

For EACH article, write ONE test question for a legal question-answering chatbot:
- Ask it the way a normal person would, in plain English. Do not copy the article's wording.
- The question must be answered by that article. Make it specific enough that the article is the right place to look.
- Mention the document's name (or a short common name) in the question.
- Then copy answer_quote: a short exact phrase (5 to 25 words) from the article that answers the question. Copy it character for character.

Reply with JSON only, in this form:
{{"questions": [{{"source": 1, "question": "...", "answer_quote": "..."}}, ...]}}

{articles}"""

OFF_TOPIC = [
    "What is the minimum wage in Germany in 2025?",
    "How do I bake sourdough bread?",
    "What penalty does the Rome Statute set for tax evasion?",
    "Who won the FIFA World Cup in 2022?",
    "How many vacation days do employees get by law in France?",
    "What is the speed limit on motorways in Italy?",
    "How do I apply for a US tourist visa?",
    "What is the capital gains tax rate in the United Kingdom?",
    "Which programming language is best for beginners?",
    "What are the side effects of ibuprofen?",
    "How much does it cost to register a company in Dubai?",
    "What does the GDPR say about cookie banners?",
    "When is the next election in Brazil?",
    "How do I file for divorce in Canada?",
    "What is the boiling point of water at high altitude?",
]


# Treaty "paperwork" articles (signing, ratifying, leaving, entry into force, amendments):
# real users rarely ask about them, so they are skipped.
PAPERWORK = re.compile(
    r"ratif|denunc|denounce|accession|accede|signature|enter(s|ed)? into force|"
    r"entry into force|instrument of|deposit|amendment|revision|authentic|"
    r"registration with the secretariat|director-general of the international labour office",
    re.IGNORECASE)


def load_articles():
    """All articles as dicts (doc_id, title, article, text), long articles' parts joined."""
    parts = defaultdict(list)
    for c in json.loads(CHUNKS_FILE.read_text(encoding="utf-8")):
        if c["article"] and c["article"] != "None":
            parts[(c["doc_id"], c["article"])].append(c)
    articles = []
    for (doc_id, article), chunks in parts.items():
        chunks.sort(key=lambda c: int(c["chunk_id"].rsplit("_", 1)[1]))
        text = "\n".join(c["text"] for c in chunks)
        if len(text) >= MIN_CHARS and not PAPERWORK.search(text):
            articles.append({"doc_id": doc_id, "title": chunks[0]["title"],
                             "article": article, "text": text[:MAX_CHARS]})
    return articles


def pick_articles(articles):
    """One random article from each of N_ARTICLES random documents."""
    rng = random.Random(SEED)
    by_doc = defaultdict(list)
    for a in articles:
        by_doc[a["doc_id"]].append(a)
    docs = sorted(by_doc)
    rng.shuffle(docs)
    return [rng.choice(by_doc[d]) for d in docs[:N_ARTICLES]]


def normalize(text):
    """For comparing quotes: lower case, straight quotes, single spaces."""
    text = text.lower().replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", text).strip()


def parse_json(reply):
    """Take the JSON object out of the reply (ignores <think> text or ``` fences)."""
    reply = re.sub(r"<think>.*?</think>", "", reply, flags=re.DOTALL)
    start, end = reply.find("{"), reply.rfind("}")
    return json.loads(reply[start:end + 1])


def ask(client, batch):
    articles = "\n\n".join(f"[{i}] {a['title']} - {a['article']}\n{a['text']}"
                           for i, a in enumerate(batch, start=1))
    response = client.chat.completions.create(
        model=GEN_MODEL,
        messages=[{"role": "user", "content": PROMPT.format(n=len(batch), articles=articles)}],
        temperature=0.7,  # some variety in how questions are asked
        max_completion_tokens=900,  # free plan: max 1000 output tokens per minute
    )
    return parse_json(response.choices[0].message.content)["questions"]


def save(data):
    OUT_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    client = get_client()
    chosen = pick_articles(load_articles())
    data = (json.loads(OUT_FILE.read_text(encoding="utf-8")) if OUT_FILE.exists()
            else {"model": GEN_MODEL, "done_batches": [], "dropped": [], "questions": []})

    batches = [chosen[i:i + BATCH_SIZE] for i in range(0, len(chosen), BATCH_SIZE)]
    for b, batch in enumerate(batches):
        if b in data["done_batches"]:
            continue  # already made in an earlier run
        try:
            try:
                items = ask(client, batch)
            except RateLimitError as e:
                if "per day" in str(e.message):
                    raise
                print(f"batch {b + 1}: per-minute limit, waiting 60 s and trying again")
                time.sleep(60)
                items = ask(client, batch)
        except RateLimitError as e:
            print(f"Groq limit reached; progress saved. Run again later.\n{e.message}")
            return
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            print(f"batch {b + 1}: could not read the reply ({e}); will retry next run")
            continue
        for item in items:
            try:
                a = batch[int(item["source"]) - 1]
                question, quote = item["question"].strip(), item["answer_quote"].strip()
            except (KeyError, ValueError, IndexError, TypeError, AttributeError):
                continue
            if normalize(quote) in normalize(a["text"]):
                data["questions"].append({
                    "id": f"g{sum(q['type'] == 'generated' for q in data['questions']) + 1:03}",
                    "question": question,
                    "type": "generated", "doc_ids": [a["doc_id"]], "title": a["title"],
                    "article": a["article"], "answer_quote": quote})
            else:  # the model did not copy the quote exactly: not a reliable test question
                data["dropped"].append({"doc_id": a["doc_id"], "article": a["article"],
                                        "question": question, "answer_quote": quote})
        data["done_batches"].append(b)
        save(data)
        print(f"batch {b + 1}/{len(batches)}: {len(data['questions'])} questions kept, "
              f"{len(data['dropped'])} dropped")
        time.sleep(PAUSE_SECONDS)

    if not any(q["type"] == "out-of-scope" for q in data["questions"]):
        for i, question in enumerate(OFF_TOPIC, start=1):
            data["questions"].append({"id": f"o{i:03}", "question": question,
                                      "type": "out-of-scope", "doc_ids": [], "title": None,
                                      "article": None, "answer_quote": None})
        save(data)
    print(f"\nDone: {len(data['questions'])} questions in {OUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
