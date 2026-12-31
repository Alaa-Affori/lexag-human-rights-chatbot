"""Search for a question and return passages for the chatbot.

When a search result is one part of a long article, the passage is the WHOLE article
(all its parts joined), so the answer cannot be in a part the chatbot never sees.

Each search is recorded in LangSmith when LANGSMITH_TRACING=true (see generation.py).
"""
from langsmith import traceable

from embedding import get_embeddings, get_store

DEFAULT_METHOD = "C_article"
MAX_PASSAGE_CHARS = 4000  # longer articles: only the found part and its neighbours


def chunk_number(chunk_id):
    return int(chunk_id.rsplit("_", 1)[1])  # "doc_056_C_12" -> 12


def article_parts(store, doc_id, article):
    """All chunks of one article, in document order, as (chunk_id, metadata) pairs."""
    got = store.get(where={"$and": [{"doc_id": doc_id}, {"article": article}]})
    return sorted(zip(got["ids"], got["metadatas"]), key=lambda p: chunk_number(p[0]))


def join_parts(parts):
    """Join the parts' texts; the repeated heading line of parts 2, 3, ... is removed."""
    texts = [parts[0][1]["text"]]
    for _, md in parts[1:]:
        first, _, rest = md["text"].partition("\n")
        texts.append(rest.strip() if rest else first)
    return "\n".join(texts)


def expand(store, chunk_id, md):
    """The passage for one search result: whole article, or the part and its neighbours."""
    if not md["article"]:
        return [chunk_id], md["text"]
    parts = article_parts(store, md["doc_id"], md["article"])
    ids = [p[0] for p in parts]
    if chunk_id not in ids:  # should not happen; be safe
        return [chunk_id], md["text"]
    if sum(len(p[1]["text"]) for p in parts) > MAX_PASSAGE_CHARS:
        i = ids.index(chunk_id)
        parts = parts[max(0, i - 1):i + 2]
    return [p[0] for p in parts], join_parts(parts)


def _trace_inputs(inputs):
    """What LangSmith records for the search step (never the store or model objects)."""
    return {"question": inputs.get("question"), "k": inputs.get("k"),
            "method": inputs.get("method")}


def _trace_outputs(passages):
    """Show the found articles in LangSmith as documents."""
    return {"documents": [{"type": "Document", "page_content": p["text"],
                           "metadata": {"doc_id": p["doc_id"], "title": p["title"],
                                        "article": p["article"], "url": p["url"]}}
                          for p in passages]}


@traceable(run_type="retriever", name="Search articles",
           process_inputs=_trace_inputs, process_outputs=_trace_outputs)
def retrieve(question, k=5, method=DEFAULT_METHOD, embeddings=None, store=None):
    """Return up to k passages: dicts with doc_id, title, url, article, text, chunk_ids."""
    store = store or get_store(method, embeddings or get_embeddings())
    passages, seen = [], set()
    # Ask for more results than needed: two results from the same article become one passage.
    for doc in store.similarity_search(question, k=k * 3):
        chunk_id, md = doc.id, doc.metadata
        if chunk_id in seen:
            continue
        ids, text = expand(store, chunk_id, md)
        seen.update(ids)
        passages.append({"doc_id": md["doc_id"], "title": md["title"], "url": md["url"],
                         "article": md["article"], "text": text, "chunk_ids": ids})
        if len(passages) == k:
            break
    return passages


if __name__ == "__main__":
    for p in retrieve("Who is considered a refugee under the 1951 Refugee Convention?", k=3):
        print(f"{p['doc_id']} | {p['article'] or '-'} | {len(p['chunk_ids'])} part(s), "
              f"{len(p['text'])} chars | {p['text'][:80]!r}")
