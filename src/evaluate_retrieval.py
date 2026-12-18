"""Retrieval test: ask the 32 test questions to each Chroma collection and check the top results."""
import json
import statistics

from chunking import METHODS, ROOT, chunk_all, load_documents
from embedding import get_embeddings, get_store
from retrieval import retrieve

QUESTIONS_PATH = ROOT / "data" / "eval" / "retrieval_questions.json"
RESULTS_PATH = ROOT / "data" / "eval" / "retrieval_results.json"
TOP_K = 5


def is_hit(md, q):
    """Correct = right document AND the chunk contains the answer quote."""
    return md["doc_id"] in q["doc_ids"] and q["answer_quote"] in md["text"]


def is_right_article(md, q):
    """Right document AND right article label (only method C has article labels)."""
    wanted = q["article"] if isinstance(q["article"], list) else [q["article"]]
    return md["doc_id"] in q["doc_ids"] and md["article"] != "" and md["article"] in wanted


def first_rank(results, check, q):
    """Position (1-5) of the first result that passes the check, or None."""
    return next((i + 1 for i, md in enumerate(results) if check(md, q)), None)


def evaluate(method, questions, embeddings):
    store = get_store(method, embeddings)
    rows = []
    for q in questions:
        results = [d.metadata for d in store.similarity_search(q["question"], k=TOP_K)]
        rows.append({
            "id": q["id"], "type": q["type"],
            "quote_rank": first_rank(results, is_hit, q),
            "doc_rank": first_rank(results, lambda md, q: md["doc_id"] in q["doc_ids"], q),
            "article_rank": first_rank(results, is_right_article, q),
            "top_results": [f"{md['doc_id']} {md['article']}".strip() for md in results],
        })
    return rows


def evaluate_whole_article(questions, embeddings):
    """Method C, but each result is expanded to its whole article (see retrieval.py)."""
    store = get_store("C_article", embeddings)
    rows = []
    for q in questions:
        passages = retrieve(q["question"], k=TOP_K, store=store)
        rows.append({
            "id": q["id"], "type": q["type"],
            "quote_rank": first_rank(passages, is_hit, q),
            "doc_rank": first_rank(passages, lambda md, q: md["doc_id"] in q["doc_ids"], q),
            "article_rank": first_rank(passages, is_right_article, q),
            "avg_chars": round(sum(len(p["text"]) for p in passages) / len(passages)),
            "top_results": [f"{p['doc_id']} {p['article']}".strip() for p in passages],
        })
    return rows


def count(rows, key, k):
    return sum(1 for r in rows if r[key] and r[key] <= k)


if __name__ == "__main__":
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    embeddings = get_embeddings()
    all_rows = {m: evaluate(m, questions, embeddings) for m in METHODS}
    all_rows["C_whole_art"] = evaluate_whole_article(questions, embeddings)
    n = len(questions)

    print(f"\n{'Method':<12} {'quote top-1':>11} {'top-3':>6} {'top-5':>6} {'| right doc top-5':>17} "
          f"{'right article top-5':>20} {'avg chars/result':>17}")
    for m, rows in all_rows.items():
        art = f"{count(rows, 'article_rank', 5):>3}/{n}" if m.startswith("C") else "   -"
        if "avg_chars" in rows[0]:
            avg = round(sum(r["avg_chars"] for r in rows) / len(rows))
        else:
            avg = round(statistics.mean(len(c["text"]) for c in chunk_all(load_documents(), m)))
        print(f"{m:<12} {count(rows, 'quote_rank', 1):>7}/{n} {count(rows, 'quote_rank', 3):>3}/{n} "
              f"{count(rows, 'quote_rank', 5):>3}/{n} {count(rows, 'doc_rank', 5):>11}/{n} {art:>16} {avg:>17}")

    print("\nPer question (position of the result with the answer quote, '-' = not in top 5):")
    print(f"{'id':<4} {'type':<10} " + " ".join(f"{m[0] if m in METHODS else 'C+':>3}" for m in all_rows))
    for i, q in enumerate(questions):
        print(f"{q['id']:<4} {q['type']:<10} " + " ".join(f"{(all_rows[m][i]['quote_rank'] or '-'):>3}" for m in all_rows))

    RESULTS_PATH.write_text(json.dumps(all_rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved details to {RESULTS_PATH.relative_to(ROOT)}")
