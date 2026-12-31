"""Ask Lexag one question in the terminal and check the answer (uses 1 Groq request).

Run from the project folder:
    venv\\Scripts\\python .claude\\skills\\ask\\scripts\\ask.py "Who is a refugee under the 1951 Convention?"
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "src"))
sys.stdout.reconfigure(encoding="utf-8")

from langsmith import tracing_context  # noqa: E402

from generation import answer  # noqa: E402

NOT_FOUND = "could not find this in the documents"


def main():
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        raise SystemExit('Give a question, e.g. ask.py "What does Article 3 of the UDHR say?"')
    with tracing_context(tags=["ask"], metadata={"source": "ask"}):
        result = answer(question)
    text, sources = result["answer"], result["sources"]
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text)})

    print("QUESTION:", question)
    print("\nANSWER:\n" + text)
    print("\nSOURCES GIVEN TO THE MODEL (* = cited in the answer):")
    for s in sources:
        mark = "*" if s["number"] in cited else " "
        print(f" {mark} [{s['number']}] {s['doc_id']} | {s['title']} | {s['article'] or 'no article'}")

    print("\nCHECKS:")
    print("  has citations:          ", "yes" if cited else "NO")
    print("  citations point to a source:",
          "yes" if all(1 <= n <= len(sources) for n in cited) else "NO (a number has no source)")
    named = [s["article"] for s in sources
             if s["number"] in cited and s["article"]
             and re.search(rf"\b{re.escape(s['article'])}\b", text, re.I)]
    print("  cited article named in text:", ", ".join(named) if named else "no")
    print("  said 'could not find':  ", "YES" if NOT_FOUND in text.lower() else "no")


if __name__ == "__main__":
    main()
