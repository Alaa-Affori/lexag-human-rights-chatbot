import json
from collections import Counter
from pathlib import Path

import pandas as pd

import cleaning

ROOT = Path(__file__).resolve().parent.parent
RAW_JSON = ROOT / "data" / "scraped" / "raw_pages.json"
CLEANED_JSON = ROOT / "data" / "processed" / "cleaned_pages.json"
DUPLICATES_CSV = ROOT / "data" / "reports" / "duplicates_removed.csv"

# Near-duplicates found by comparing all documents (approved by mentor, Option 1).
# doc_id -> (doc_id kept instead, reason)
MANUAL_REMOVALS = {
    "doc_112": ("doc_092", "same Fourth Geneva Convention text (98% shared)"),
    "doc_084": ("doc_008", "same Convention on the Nationality of Married Women (98% shared)"),
    "doc_118": ("doc_014", "same Statutory Limitations Convention; differs only in formatting"),
    "doc_066": ("doc_063", "2005 draft of the Disappearance Convention, not the final text"),
    "doc_065": ("doc_063 + doc_135", "UN report containing the Disappearance Convention and the "
                                     "Indigenous Peoples Declaration, which are kept separately"),
    "doc_124": ("doc_122 + doc_123 + doc_125 + doc_126",
                "combined page: the Convention and its Protocols I-III, which are kept separately"),
}

# Documents whose page also contains another document that is kept separately:
# the text is cut where that other document starts. doc_id -> start of the part to cut
TRIM_FROM = {
    "doc_080": "Optional Protocol to the Convention on the Rights of Persons with Disabilities",  # = doc_081
}


def trim(doc):
    marker = TRIM_FROM.get(doc["doc_id"])
    if marker:
        i = doc["text"].find(marker)
        if i == -1:
            print(f"   WARNING: trim marker not found in {doc['doc_id']}")
        else:
            doc["text"] = doc["text"][:i].strip()
    return doc


def text_for_comparison(text, title):
    """Used only to compare two documents. Ignores spaces, line breaks,
    and a title that is written twice in a row at the start."""
    t = " ".join(text.split())
    title = " ".join(title.split())
    if t.startswith(title + " " + title):
        t = t[len(title) + 1:]
    return t


def main():
    raw_pages = json.loads(RAW_JSON.read_text(encoding="utf-8"))

    # 1. Basic cleaning
    docs = []
    for p in raw_pages:
        text, _ = cleaning.clean_text(p["raw_text"])
        docs.append(trim(
            {"doc_id": p["doc_id"], "title": p["title"], "url": p["url"], "text": text}))

    # 2. Same title AND identical text: keep only the first one.
    #    Also remove the near-duplicates listed in MANUAL_REMOVALS.
    kept, removed = [], []
    seen = {}  # (title, text) -> doc_id of the document we kept
    for d in docs:
        key = (d["title"], text_for_comparison(d["text"], d["title"]))
        info = {"doc_id": d["doc_id"], "title": d["title"], "url": d["url"]}
        if key in seen:
            removed.append({**info, "duplicate_of": seen[key],
                            "reason": "exact duplicate (same title and text)"})
        elif d["doc_id"] in MANUAL_REMOVALS:
            kept_instead, reason = MANUAL_REMOVALS[d["doc_id"]]
            removed.append({**info, "duplicate_of": kept_instead, "reason": reason})
        else:
            seen[key] = d["doc_id"]
            kept.append(d)

    # 3. Save
    CLEANED_JSON.parent.mkdir(parents=True, exist_ok=True)
    DUPLICATES_CSV.parent.mkdir(parents=True, exist_ok=True)
    CLEANED_JSON.write_text(json.dumps(
        kept, ensure_ascii=False, indent=2), encoding="utf-8")
    pd.DataFrame(removed, columns=["doc_id", "title", "url", "duplicate_of", "reason"]).to_csv(
        DUPLICATES_CSV, index=False, encoding="utf-8-sig")

    counts = Counter(d["title"] for d in docs)
    print(f"Documents cleaned: {len(docs)}")
    print(
        f"Titles used by more than one document: {sum(1 for n in counts.values() if n > 1)}")
    print(f"Kept: {len(kept)} | Removed as duplicates: {len(removed)}")
    for r in removed:
        print(
            f"   removed {r['doc_id']} (same as {r['duplicate_of']}) | {r['title'][:60]}")


if __name__ == "__main__":
    main()
