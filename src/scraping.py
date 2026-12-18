from langchain_community.document_loaders import WebBaseLoader
import pandas as pd
from pathlib import Path
from datetime import date
import time
import json
import os
os.environ["USER_AGENT"] = "lexag-rag-project/1.0"


ROOT = Path(__file__).resolve().parent.parent
INPUT_CSV = ROOT / "data" / "raw" / "human_rights_links.csv"
RAW_JSON = ROOT / "data" / "scraped" / "raw_pages.json"
FAILED_JSON = ROOT / "data" / "scraped" / "failed_links.json"


def scrape_url(url, retries=3):
    for attempt in range(1, retries + 1):
        try:
            docs = WebBaseLoader(url).load()
            return docs[0].page_content
        except Exception as e:
            print(f"  attempt {attempt} failed: {e}")
            time.sleep(2)
    return None


def main():
    if RAW_JSON.exists():
        print(
            f"STOP: {RAW_JSON.name} already exists. Raw data is never overwritten.")
        print("Rename or delete it yourself if you really want to scrape again.")
        return

    df = pd.read_csv(INPUT_CSV)
    pages, failed = [], []

    for i, row in df.iterrows():
        doc_id = f"doc_{i + 1:03d}"
        print(f"[{i + 1}/{len(df)}] {doc_id} - {row['Title']}")

        raw_text = scrape_url(row["URL"])

        if raw_text is None:
            failed.append(
                {"doc_id": doc_id, "title": row["Title"], "url": row["URL"]})
            continue

        pages.append({
            "doc_id": doc_id,
            "title": row["Title"],
            "url": row["URL"],
            "raw_text": raw_text,
            "scraped_at": str(date.today()),
        })
        time.sleep(1)  # be polite to the website

    RAW_JSON.write_text(json.dumps(
        pages, ensure_ascii=False, indent=2), encoding="utf-8")
    FAILED_JSON.write_text(json.dumps(
        failed, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nDone. Scraped: {len(pages)} | Failed: {len(failed)}")


if __name__ == "__main__":
    main()
