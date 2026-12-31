"""Compare two runs of the 32-question test (results files from src/evaluate_generation.py).

No API use. Run from the project folder:
    venv\\Scripts\\python .claude\\skills\\evaluate\\scripts\\compare_results.py OLD.json NEW.json
"""
import json
import sys
from pathlib import Path

CHECKS = [("right_doc_given", "right document given to the model", True),
          ("article_mentioned", "expected article named in the answer", True),
          ("has_citation", "answer has citations", True),
          ("said_not_found", "said 'could not find'", False)]   # False = lower is usually better
sys.stdout.reconfigure(encoding="utf-8")


def load(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data, {r["id"]: r for r in data["results"]}


def score(rows, key):
    values = [r[key] for r in rows.values() if r.get(key) is not None]
    return sum(values), len(values)


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: compare_results.py OLD.json NEW.json")
    (old_data, old), (new_data, new) = load(sys.argv[1]), load(sys.argv[2])
    print(f"OLD: {sys.argv[1]}  (model {old_data.get('model')}, prompt {old_data.get('prompt_version', '?')})")
    print(f"NEW: {sys.argv[2]}  (model {new_data.get('model')}, prompt {new_data.get('prompt_version', '?')})")
    if set(old) != set(new):
        print(f"Note: the runs have different questions ({len(old)} vs {len(new)}); comparing the shared ones.")

    print(f"\n{'check':40} {'old':>7} {'new':>7}  change")
    for key, label, higher_is_better in CHECKS:
        (o, on), (n, nn) = score(old, key), score(new, key)
        diff = n - o
        verdict = "same" if diff == 0 else ("better" if (diff > 0) == higher_is_better else "WORSE")
        print(f"{label:40} {o:>3}/{on:<3} {n:>3}/{nn:<3}  {diff:+d} {verdict}")

    print("\nQuestions that changed:")
    changed = 0
    for qid in sorted(set(old) & set(new)):
        diffs = [f"{key}: {old[qid].get(key)} -> {new[qid].get(key)}" for key, _, _ in CHECKS
                 if old[qid].get(key) != new[qid].get(key)]
        if diffs:
            changed += 1
            print(f"  {qid} {new[qid]['question'][:60]}")
            for d in diffs:
                print(f"      {d}")
    print(f"  {changed} question(s) changed")


if __name__ == "__main__":
    main()
