"""Check content for the start page before it is added to app/content.py.

Run from the project folder with the project's Python:

  Find which document and article contain a sentence (no API use):
    venv\\Scripts\\python .claude\\skills\\add-content\\scripts\\check_content.py find "All human beings are born free"

  Check a quote word for word (no API use). --article is the label IN THE DATA (e.g. "Article I"):
    ... check_content.py quote --doc doc_028 --article "Article I" --text "All human beings are born free and equal in dignity and rights."

  Test a question through the chatbot (1 Groq request). Passes if the answer cites the document
  (and the article, if given) and does not say "could not find":
    ... check_content.py question --doc doc_028 --article "Article 5" --text "What does Article 5 of the Universal Declaration of Human Rights say about torture?"

Exit code 0 = passed, 1 = failed.
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CHUNKS = ROOT / "data" / "chunks" / "chunks_article.json"
sys.stdout.reconfigure(encoding="utf-8")


def norm(text):
    """Same text with curly quotes made straight and all spaces/line breaks made single spaces."""
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'), ("\u201d", '"'), ("\u00a0", " ")):
        text = text.replace(a, b)
    return re.sub(r"\s+", " ", text).strip()


def load_articles():
    """{(doc_id, article): {"title":..., "text": all parts joined in order}}"""
    parts = defaultdict(list)
    for c in json.loads(CHUNKS.read_text(encoding="utf-8")):
        parts[(c["doc_id"], c["article"])].append(c)
    articles = {}
    for key, chunks in parts.items():
        chunks.sort(key=lambda c: int(c["chunk_id"].rsplit("_", 1)[1]))
        articles[key] = {"title": chunks[0]["title"], "text": " ".join(c["text"] for c in chunks)}
    return articles


def cmd_find(args):
    needle = norm(args.text).lower()
    hits = [(doc, art, a["title"]) for (doc, art), a in load_articles().items()
            if needle in norm(a["text"]).lower()]
    for doc, art, title in sorted(hits, key=lambda h: (h[0], str(h[1]))):
        print(f"{doc} | {title} | data article label: {art!r}")
    print(f"{len(hits)} match(es)")
    return 0 if hits else 1


def cmd_quote(args):
    a = load_articles().get((args.doc, args.article))
    if a is None:
        print(f"FAIL: no article {args.article!r} in {args.doc}. Use `find` to look up the label.")
        return 1
    if norm(args.text) in norm(a["text"]):
        print(f"OK: the quote appears word for word in {args.doc} ({a['title']}) {args.article}.")
        return 0
    print(f"FAIL: the quote is NOT word for word in {args.doc} {args.article}. Article text:")
    print("  " + norm(a["text"])[:600])
    return 1


def cmd_question(args):
    sys.path.insert(0, str(ROOT / "src"))
    from langsmith import tracing_context
    from generation import answer
    with tracing_context(tags=["ask"], metadata={"source": "add-content"}):
        result = answer(args.text)
    text = result["answer"]
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", text)}
    cited_sources = [s for s in result["sources"] if s["number"] in cited]
    print("ANSWER:", text[:400].replace("\n", " "), "..." if len(text) > 400 else "")
    print("CITED:", [f"{s['doc_id']} {s['article']}" for s in cited_sources])
    ok_doc = any(s["doc_id"] == args.doc and (args.article is None or s["article"] == args.article)
                 for s in cited_sources)
    not_found = "could not find" in text.lower()
    passed = ok_doc and not not_found
    want = args.doc + (f" {args.article}" if args.article else "")
    print("PASS" if passed else "FAIL", f"- expected a citation of {want}",
          "| said 'could not find'" if not_found else "")
    return 0 if passed else 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("find"); f.add_argument("text")
    q = sub.add_parser("quote"); q.add_argument("--doc", required=True)
    q.add_argument("--article", required=True); q.add_argument("--text", required=True)
    t = sub.add_parser("question"); t.add_argument("--doc", required=True)
    t.add_argument("--article"); t.add_argument("--text", required=True)
    args = p.parse_args()
    return {"find": cmd_find, "quote": cmd_quote, "question": cmd_question}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
