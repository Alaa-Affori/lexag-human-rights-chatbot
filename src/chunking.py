"""Chunking for Lexag: three methods to compare (A fixed, B recursive, C by article)."""
import json
import re
import statistics
from pathlib import Path

from langchain_text_splitters import CharacterTextSplitter, RecursiveCharacterTextSplitter

ROOT = Path(__file__).resolve().parent.parent
INPUT_PATH = ROOT / "data" / "processed" / "cleaned_pages.json"
CHUNK_SIZE, OVERLAP = 1000, 200
MAX_ARTICLE = 1500  # method C: longer articles are cut again

fixed_splitter = CharacterTextSplitter(separator="", chunk_size=CHUNK_SIZE, chunk_overlap=OVERLAP)
recursive_splitter = RecursiveCharacterTextSplitter(
    separators=["\n\n", "\n", ". ", " ", ""], chunk_size=CHUNK_SIZE, chunk_overlap=OVERLAP
)

# A heading line is "Article 1", "ARTICLE 12" or "Article IV", optionally followed by
# "." or ":", and then EITHER nothing OR a dash and a short title ("Article 1 - Meaning
# of tolerance", "Article 2.-Definitions"). So "Article 43, invite that ..." is a
# reference inside a sentence, not a heading.
ARTICLE_HEADING = re.compile(
    r"^[ \t]*(?:Article|ARTICLE)[ \t]+(\d+|[IVXLC]+)[ \t]*[.:]?[ \t]*(?:[-–—].*)?$", re.M
)

# Old treaties (e.g. The Laws of War on Land) write "Article 1. text", then "Art. 2. text",
# "Art. 3. text": heading and text on the SAME line. Only in documents that use "Art. N."
# do we accept these two forms, because elsewhere "Article 43. ..." can end a sentence.
OLD_STYLE_ART = re.compile(r"^[ \t]*(?:Art|ART)\.?[ \t]*(\d+|[IVXLC]+)\.[ \t]", re.M)
OLD_STYLE_ARTICLE = re.compile(r"^[ \t]*(?:Article|ARTICLE)[ \t]+(\d+|[IVXLC]+)\.[ \t]", re.M)


def heading_patterns(text):
    """The heading rules to use for this document."""
    if OLD_STYLE_ART.search(text):
        return [ARTICLE_HEADING, OLD_STYLE_ART, OLD_STYLE_ARTICLE]
    return [ARTICLE_HEADING]


# Lines that start a new item or heading: never glue them to the line before.
STRUCTURE_START = re.compile(
    r"^[ \t]*(?:\d+\.|\(?[a-zA-Z0-9]{1,4}\)|[ivxlc]+\.|[-•*]"
    r"|(?:Article|ARTICLE|Art|ART|Rule|RULE|Principle|PRINCIPLE|Section|SECTION"
    r"|Part|PART|Chapter|CHAPTER)\b)"
)
SENTENCE_END = tuple(".:;!?")
MIN_WRAPPED_LINE = 40  # the website wrapped text at ~50-90 characters; shorter lines are titles


def join_broken_lines(text):
    """Glue lines that the website broke in the middle of a sentence. Blank lines,
    headings, titles and list items are kept as they are."""
    lines = text.split("\n")
    out = [lines[0]]
    for line in lines[1:]:
        prev = out[-1].rstrip()
        broken = (
            prev and line.strip()
            and len(prev) >= MIN_WRAPPED_LINE
            and not prev.endswith(SENTENCE_END)
            and not prev.isupper()                 # ALL-CAPS title
            and not ARTICLE_HEADING.match(prev)    # "Article 11 - Building partnerships ..."
            and not STRUCTURE_START.match(line)
        )
        if broken:
            out[-1] = prev + " " + line.strip()
        else:
            out.append(line)
    return "\n".join(out)


def load_documents(path=INPUT_PATH):
    """Read the cleaned documents and glue broken lines (the same text for all 3 methods)."""
    with open(path, encoding="utf-8") as f:
        docs = json.load(f)
    for doc in docs:
        doc["text"] = join_broken_lines(doc["text"])
    return docs


MIN_CHUNK = 100  # shorter chunks that do not end a sentence are fragments (e.g. "PART I")


def is_fragment(text):
    return len(text) < MIN_CHUNK and not text.endswith((".", "!", "?"))


def glue(first, second):
    # "9" + ". In its resolution ..." -> "9. In its resolution ..." (no new line before punctuation)
    return first + second if second[:1] in ".,;:)" else f"{first}\n{second}"


def drop_heading(text):
    """Remove the first line (the repeated article heading) of a part of a long article."""
    return text.split("\n", 1)[1].strip() if "\n" in text else ""


def merge_fragments(pieces):
    """Fragments (titles like "PART I", "Article 8\\nWar crimes", "The General Assembly,")
    are not deleted: they are merged into a neighbour chunk of the same document."""
    out = []
    i = 0
    while i < len(pieces):
        text, article = pieces[i]
        if not is_fragment(text):
            out.append((text, article))
        elif article and out and out[-1][1] == article:
            # End of a long article: add it to the part before (without its repeated heading).
            prev_text, _ = out[-1]
            rest = drop_heading(text)
            out[-1] = (glue(prev_text, rest) if rest else prev_text, article)
        elif i + 1 < len(pieces):
            # Title or opening words: put them in front of the next chunk.
            next_text, next_article = pieces[i + 1]
            if article and next_article == article:
                next_text = drop_heading(next_text)
            pieces[i + 1] = (glue(text, next_text), next_article or article)
        elif out:
            out[-1] = (glue(out[-1][0], text), out[-1][1])  # last chunk of the document
        else:
            out.append((text, article))  # the document is only this short text
        i += 1
    return out


def make_chunks(doc, pieces, method):
    """Turn (text, article) pairs into chunk dicts that keep the document's metadata.
    article is a label like "Article 5", or None when the text is not one article."""
    pieces = merge_fragments([(t.strip(), a) for t, a in pieces if t.strip()])
    return [
        {"chunk_id": f"{doc['doc_id']}_{method}_{i}", "doc_id": doc["doc_id"],
         "title": doc["title"], "url": doc["url"], "article": a, "text": t}
        for i, (t, a) in enumerate(pieces)
    ]


def no_article(texts):
    return [(t, None) for t in texts]


def chunk_fixed(doc):
    """Method A: cut every 1000 characters (200 overlap), ignoring words and sentences."""
    return make_chunks(doc, no_article(fixed_splitter.split_text(doc["text"])), "A")


def chunk_recursive(doc):
    """Method B: try to cut at paragraphs, then lines, then sentences, then words."""
    return make_chunks(doc, no_article(recursive_splitter.split_text(doc["text"])), "B")


def find_heading(piece, patterns):
    """The heading at the start of a piece (a regex match), or None (e.g. the preamble)."""
    return next((m for p in patterns if (m := p.match(piece))), None)


def split_by_article(text):
    """Return the text pieces between article headings ([] if the text has no headings)."""
    starts = sorted({m.start() for p in heading_patterns(text) for m in p.finditer(text)})
    if not starts:
        return []
    bounds = [0] + starts + [len(text)]  # piece before the first article = preamble
    return [text[a:b] for a, b in zip(bounds, bounds[1:])]


def chunk_by_article(doc):
    """Method C: one chunk per article; long articles and docs without articles use method B."""
    pieces = split_by_article(doc["text"])
    if not pieces:
        return make_chunks(doc, no_article(recursive_splitter.split_text(doc["text"])), "C")
    patterns = heading_patterns(doc["text"])
    out = []
    for piece in pieces:
        piece = piece.strip()
        m = find_heading(piece, patterns)
        article = f"Article {m.group(1)}" if m else None  # "ARTICLE 12" and "Art. 12." -> "Article 12"
        if len(piece) <= MAX_ARTICLE:
            out.append((piece, article))
            continue
        # Long article: cut the body, and repeat the heading (e.g. "Article 2") on every part.
        heading, body = (m.group(0).strip(), piece[m.end():]) if m else ("", piece)
        out += [(f"{heading}\n{part}", article) for part in recursive_splitter.split_text(body)]
    return make_chunks(doc, out, "C")


METHODS = {"A_fixed": chunk_fixed, "B_recursive": chunk_recursive, "C_article": chunk_by_article}


def chunk_all(docs, method):
    return [c for doc in docs for c in METHODS[method](doc)]


# Method chosen after comparing A, B and C (A and B stay here for the later retrieval test).
CHOSEN_METHOD = "C_article"
OUTPUT_PATH = ROOT / "data" / "chunks" / "chunks_article.json"


def save_chunks(chunks, path=OUTPUT_PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    docs = load_documents()
    print(f"{'Method':<12} {'Chunks':>7} {'Min':>6} {'Avg':>6} {'Max':>6}")
    for name in METHODS:
        lengths = [len(c["text"]) for c in chunk_all(docs, name)]
        print(f"{name:<12} {len(lengths):>7} {min(lengths):>6} "
              f"{round(statistics.mean(lengths)):>6} {max(lengths):>6}")

    chunks = chunk_all(docs, CHOSEN_METHOD)
    save_chunks(chunks)
    print(f"\nSaved {len(chunks)} chunks ({CHOSEN_METHOD}) to {OUTPUT_PATH.relative_to(ROOT)}")
