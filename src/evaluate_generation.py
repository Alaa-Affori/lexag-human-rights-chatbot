"""Run the 32 test questions through the full chatbot (retrieval + Groq) and check the answers.

Automatic checks per question:
  right_doc_given    - was the expected document among the sources sent to the model?
  article_mentioned  - does the answer name the expected article (e.g. "Article 33")?
  has_citation       - does the answer cite a source like [1]?
  said_not_found     - did the model say it could not find the answer?
The answers themselves still need a human read: are they correct and complete?

Run from the project folder (takes a few minutes, pauses between questions for Groq's limits):
    venv\\Scripts\\python src\\evaluate_generation.py
Results: data/eval/generation_results.json

To re-check saved answers after changing the checks (no Groq calls):
    venv\\Scripts\\python src\\evaluate_generation.py --rescore
"""
import json
import re
import sys
import time
from pathlib import Path

from langsmith import tracing_context

from embedding import get_embeddings, get_store
from generation import MODEL, PROMPT_VERSION, answer, clean_answer, get_client
from retrieval import DEFAULT_METHOD

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS_FILE = ROOT / "data" / "eval" / "retrieval_questions.json"
RESULTS_FILE = ROOT / "data" / "eval" / "generation_results.json"
PAUSE_SECONDS = 3  # wait between questions so the free plan limits are not hit
NOT_FOUND_TEXT = "could not find this in the documents"


def article_pattern(article):
    """'Article 33' -> matches 'Article 33' or 'Art. 33', but not 'Article 330'."""
    number = article.split()[-1]
    return rf"\b(article|art\.)\s*{re.escape(number)}\b"


def check(q, result):
    text = result["answer"]
    article = q["article"]
    return {
        "right_doc_given": any(s["doc_id"] in q["doc_ids"] for s in result["sources"]),
        "article_mentioned": (bool(re.search(article_pattern(article), text, re.IGNORECASE))
                              if article else None),
        "has_citation": bool(re.search(r"\[\d+\]", text)),
        "said_not_found": NOT_FOUND_TEXT in text.lower(),
    }


def print_summary(model, results):
    print(f"\nModel: {model}")
    for key in ["right_doc_given", "article_mentioned", "has_citation", "said_not_found"]:
        values = [r[key] for r in results if r[key] is not None]
        print(f"  {key:18} {sum(values)}/{len(values)}")
    print(f"\nSaved to {RESULTS_FILE.relative_to(ROOT)}")


def rescore():
    """Clean and re-check the saved answers again, without calling Groq."""
    data = json.loads(RESULTS_FILE.read_text(encoding="utf-8"))
    questions = {q["id"]: q for q in json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))}
    for r in data["results"]:
        r["answer"] = clean_answer(r["answer"])
        r.update(check(questions[r["id"]], r))
    RESULTS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print_summary(data["model"], data["results"])


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if "--rescore" in sys.argv:
        return rescore()
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    client = get_client()
    store = get_store(DEFAULT_METHOD, get_embeddings())  # load the embedding model once

    results = []
    for n, q in enumerate(questions, start=1):
        # LangSmith: tag test runs "eval", so they are not mixed with real use of the app
        with tracing_context(tags=["eval"], metadata={"source": "eval", "question_id": q["id"]}):
            result = answer(q["question"], client=client, store=store)
        checks = check(q, result)
        results.append({"id": q["id"], "type": q["type"], "question": q["question"],
                        "expected_title": q["title"], "expected_article": q["article"],
                        "answer_quote": q["answer_quote"], **checks,
                        "answer": result["answer"], "sources": result["sources"]})
        # save after every question, so nothing is lost if the run stops
        RESULTS_FILE.write_text(json.dumps({"model": MODEL, "prompt_version": PROMPT_VERSION,
                                            "results": results},
                                           ensure_ascii=False, indent=2), encoding="utf-8")
        flags = " ".join(f"{k}={'-' if v is None else ('Y' if v else 'N')}"
                         for k, v in checks.items())
        print(f"{n:2}/{len(questions)} {q['id']} {flags}")
        time.sleep(PAUSE_SECONDS)

    print_summary(MODEL, results)


if __name__ == "__main__":
    main()
