"""A/B testing with LangSmith experiments: run the 32 test questions for one version of Lexag.

A "variant" is one version of the chatbot settings (prompt version, number of articles, model,
temperature). Each run of a variant becomes one LangSmith **experiment** on the same dataset,
so LangSmith can show versions side by side: scores, time, tokens and cost.

Run from the project folder:
    venv\\Scripts\\python src\\ab_test.py list             # show the variants (no API use)
    venv\\Scripts\\python src\\ab_test.py setup            # upload the 32 questions once (no Groq)
    venv\\Scripts\\python src\\ab_test.py run baseline     # ~32 Groq requests, a few minutes

The scores use the same checks as src/evaluate_generation.py. A local copy of every run is saved
in data/eval/runs/ (same format), so it can also be compared with
.claude/skills/evaluate/scripts/compare_results.py.
"""
import datetime
import json
import sys
import time
from pathlib import Path

from groq import RateLimitError
from langsmith import Client, evaluate, tracing_context

from embedding import get_embeddings, get_store
from evaluate_generation import QUESTIONS_FILE, check
from generation import MODEL, PROMPTS, TEMPERATURE, TOP_K, answer, get_client
from retrieval import DEFAULT_METHOD

ROOT = Path(__file__).resolve().parent.parent
RUNS_DIR = ROOT / "data" / "eval" / "runs"
DATASET = "lexag-32-questions"
PAUSE_SECONDS = 3   # between questions, for Groq's per-minute limits

# The versions to compare. "baseline" is what the app uses now. Add new variants here.
VARIANTS = {
    "baseline": {"prompt_version": "v2", "k": TOP_K, "model": MODEL, "temperature": TEMPERATURE},
    "top3": {"prompt_version": "v2", "k": 3, "model": MODEL, "temperature": TEMPERATURE},
}


def setup():
    """Upload the 32 questions as a LangSmith dataset (only once)."""
    client = Client()
    if client.has_dataset(dataset_name=DATASET):
        count = len(list(client.list_examples(dataset_name=DATASET)))
        print(f"Dataset '{DATASET}' already exists ({count} questions). Nothing to do.")
        return
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    dataset = client.create_dataset(DATASET, description="Lexag: 32 hand-written test questions "
                                    "with the expected document and article.")
    client.create_examples(dataset_id=dataset.id, examples=[
        {"inputs": {"question": q["question"], "id": q["id"]},
         "outputs": {k: q[k] for k in ("type", "doc_ids", "title", "article", "answer_quote")}}
        for q in questions])
    print(f"Created dataset '{DATASET}' with {len(questions)} questions.")


def checks_evaluator(outputs, reference_outputs):
    """LangSmith scores for one answer: the same 4 checks as evaluate_generation.py."""
    if outputs.get("skipped"):
        return {"results": []}
    result = check(reference_outputs, outputs)
    return {"results": [{"key": key, "score": int(value)}
                        for key, value in result.items() if value is not None]}


def run(name):
    if name not in VARIANTS:
        raise SystemExit(f"Unknown variant '{name}'. Choose from: {', '.join(VARIANTS)}")
    settings = VARIANTS[name]
    if settings["prompt_version"] not in PROMPTS:
        raise SystemExit(f"Prompt version '{settings['prompt_version']}' is not in PROMPTS.")
    client, store = get_client(), get_store(DEFAULT_METHOD, get_embeddings())
    local, state = [], {"limit_hit": False}
    expected = {q["id"]: q for q in json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))}

    def target(inputs):
        if state["limit_hit"]:        # stop calling Groq after the daily limit is reached
            return {"skipped": True, "answer": "", "sources": []}
        time.sleep(PAUSE_SECONDS)
        try:
            with tracing_context(tags=["eval"], metadata={"source": "eval", "variant": name,
                                                          "question_id": inputs["id"]}):
                result = answer(inputs["question"], client=client, store=store, **settings)
        except RateLimitError:
            state["limit_hit"] = True
            print("Groq limit reached: the remaining questions are skipped.")
            return {"skipped": True, "answer": "", "sources": []}
        q = expected[inputs["id"]]
        local.append({"id": q["id"], "type": q["type"], "question": q["question"],
                      "expected_title": q["title"], "expected_article": q["article"],
                      "answer_quote": q["answer_quote"], **check(q, result),
                      "answer": result["answer"], "sources": result["sources"]})
        print(f"{len(local):2}/{len(expected)} {q['id']} done")
        return {"answer": result["answer"],
                "sources": [{k: s[k] for k in ("number", "doc_id", "title", "article")}
                            for s in result["sources"]]}

    print(f"Variant '{name}': {settings}")
    print(f"This uses about {len(expected)} Groq requests.\n")
    evaluate(target, data=DATASET, evaluators=[checks_evaluator], experiment_prefix=name,
             metadata={"variant": name, **settings}, max_concurrency=0,
             description=f"Lexag variant '{name}'")

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    out = RUNS_DIR / f"ab_{name}_{datetime.date.today()}.json"
    out.write_text(json.dumps({"model": settings["model"], "prompt_version": settings["prompt_version"],
                               "variant": name, "settings": settings, "results": local},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{len(local)} answers saved to {out}")
    for key in ("right_doc_given", "article_mentioned", "has_citation", "said_not_found"):
        values = [r[key] for r in local if r[key] is not None]
        print(f"  {key:18} {sum(values)}/{len(values)}")
    if state["limit_hit"]:
        print("NOTE: stopped early at the Groq limit. Run again tomorrow for a complete result.")
    print("Compare experiments in LangSmith: Datasets & Experiments -> " + DATASET)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    command = sys.argv[1] if len(sys.argv) > 1 else "list"
    if command == "setup":
        setup()
    elif command == "run" and len(sys.argv) > 2:
        run(sys.argv[2])
    else:
        print("Variants:")
        for name, settings in VARIANTS.items():
            print(f"  {name:10} {settings}")
        print("\nUsage: ab_test.py list | setup | run <variant>")


if __name__ == "__main__":
    main()
