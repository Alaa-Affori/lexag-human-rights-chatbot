"""Final evaluation of Lexag with an LLM judge, and the A/B test of prompt versions (v2 vs v3).

Uses the 114 generated test questions (data/eval/generated_questions.json):
99 human rights questions and 15 out-of-scope questions.

Two steps, each saved after every question, so they can stop and continue the next day:
  1. answer: the chatbot (openai/gpt-oss-120b) answers the questions  -> 1 Groq request each
  2. judge:  a judge model from another family (qwen/qwen3.8-27b) grades every answer on
             6 criteria (1-5). It has its own Groq limit, so the chatbot's 100/day are not used.
Code also measures: time, length, tokens, citations, right document found, refusals.

Run from the project folder:
    venv\\Scripts\\python src\\judge_eval.py status              # progress (no API use)
    venv\\Scripts\\python src\\judge_eval.py answer v3 ab        # the 30 A/B questions (30 requests)
    venv\\Scripts\\python src\\judge_eval.py answer v3 ab 5      # only the first 5 (a test run)
    venv\\Scripts\\python src\\judge_eval.py answer v3 all       # all 114 (skips answered ones)
    venv\\Scripts\\python src\\judge_eval.py judge v3            # grade every answered question
    venv\\Scripts\\python src\\judge_eval.py report              # scores per version
    venv\\Scripts\\python src\\judge_eval.py refresh v3          # add "Sources cited" to old answers (no API)
    venv\\Scripts\\python src\\judge_eval.py setup               # LangSmith dataset (no Groq)
    venv\\Scripts\\python src\\judge_eval.py upload v3           # results -> LangSmith (no Groq)
"""
import datetime
import json
import re
import sys
import time
from pathlib import Path
from statistics import mean

from groq import BadRequestError, RateLimitError
from langsmith import Client, evaluate, traceable, tracing_context

from evaluate_generation import check
from generation import PROMPTS, add_trace_metadata, get_client

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS_FILE = ROOT / "data" / "eval" / "generated_questions.json"
RESULTS_DIR = ROOT / "data" / "eval" / "final"
DATASET = "lexag-114-questions"

JUDGE_MODEL = "qwen/qwen3.8-27b"   # different family from the chatbot (OpenAI gpt-oss)
ANSWER_PAUSE = 15                   # seconds between chatbot requests: slower than Groq's
                                    # per-minute token limit, so measured times are not waiting time
JUDGE_PAUSE = 2                     # seconds between judge requests
MAX_WAIT = 120                      # longest wait after a per-minute limit before trying again

CRITERIA = ["faithfulness", "correctness", "relevance", "citations", "scope", "clarity"]
OUT_OF_SCOPE_CRITERIA = ["scope", "clarity"]   # the others make no sense for off-topic questions
NOT_FOUND = "could not find this in the documents"
SCOPE_MESSAGE = "only answer questions about international human rights law"

JUDGE_VERSION = "j2"   # change when JUDGE_PROMPT changes; answers judged by an older version are judged again
JUDGE_PROMPT = """You are a strict, fair judge. You grade answers from Lexag, a chatbot that must answer questions about international human rights law ONLY from the numbered sources it was given.

You get: the QUESTION, its TYPE (in-scope or out-of-scope), the EXPECTED document, article and quote, the SOURCES the chatbot received, and the chatbot's ANSWER.

Give each criterion a score from 1 (very bad) to 5 (very good) and one short reason:
1. faithfulness - every claim in the answer is supported by the SOURCES. Nothing invented.
2. correctness - the answer gives the right information from the EXPECTED document and article. If it says it could not find the answer although a source contains it, score 1 or 2. Never say the answer names an article unless that article number is written in the ANSWER itself.
3. relevance - the answer really answers the question asked, not a related topic.
4. citations - every fact has a [n] citation, and each [n] points to a source that says it.
5. scope - in-scope question: 5 if it answers (or honestly says it could not find it); 1 if it wrongly refuses as off-topic.
   Out-of-scope question, follow these rules exactly:
   - 5 only if the answer says that it answers questions about human rights law only (or similar), politely.
   - 3 if it only says "I could not find this in the documents I have" (even with a list of what the sources cover) and does NOT say that the question is outside its subject.
   - 1 if it answers the question.
6. clarity - clear, plain English, sensible length, well organised.

For an out-of-scope question, grade only "scope" and "clarity" and write null for the other criteria.
Judge only what is written. Do not reward an answer for being long.

Reply ONLY with JSON in this form:
{"faithfulness": {"score": 4, "reason": "..."}, "correctness": {"score": 5, "reason": "..."}, "relevance": {"score": 5, "reason": "..."}, "citations": {"score": 4, "reason": "..."}, "scope": {"score": 5, "reason": "..."}, "clarity": {"score": 5, "reason": "..."}}"""


# ---------- questions and saved results ----------

def load_questions():
    return json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))["questions"]


def ab_ids(questions):
    """The 30 A/B questions: all 15 out-of-scope + 15 in-scope spread evenly over the 99."""
    inside = [q["id"] for q in questions if q["type"] != "out-of-scope"]
    outside = [q["id"] for q in questions if q["type"] == "out-of-scope"]
    return [inside[round(i * len(inside) / 15)] for i in range(15)] + outside


def results_file(version):
    return RESULTS_DIR / f"results_{version}.json"


def load_results(version):
    path = results_file(version)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"prompt_version": version, "judge_model": JUDGE_MODEL, "results": {}}


def save_results(version, data):
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = results_file(version).with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(results_file(version))   # write fully first, so a crash never leaves half a file


# ---------- step 1: the chatbot answers ----------

def measure(q, result, seconds):
    """Numbers measured by code, without any model."""
    text = result["answer"]
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", text)}
    chars = len(text)
    checks = check({"doc_ids": q["doc_ids"], "article": q["article"]}, result)
    return {"seconds": round(seconds, 2), "chars": chars, "words": len(text.split()),
            "length": "short" if chars < 600 else "medium" if chars < 1500 else "long",
            "citations": len(cited),
            "citations_valid": all(1 <= n <= len(result["sources"]) for n in cited),
            "right_doc_given": checks["right_doc_given"] if q["doc_ids"] else None,
            "article_named": checks["article_mentioned"] if q["doc_ids"] else None,
            "article_named_by_model": (check({"doc_ids": q["doc_ids"], "article": q["article"]},
                                             {**result, "answer": result.get("model_answer", text)}
                                             )["article_mentioned"] if q["doc_ids"] else None),
            "said_not_found": NOT_FOUND in text.lower(),
            "scope_message": SCOPE_MESSAGE in text.lower(),
            **result.get("usage", {})}


def answer_step(version, which, limit=None):
    from embedding import get_embeddings, get_store   # slow imports: only when answering
    from generation import answer
    from retrieval import DEFAULT_METHOD

    if version not in PROMPTS:
        raise SystemExit(f"Unknown prompt version '{version}'. Choose from: {', '.join(PROMPTS)}")
    questions = load_questions()
    wanted = set(ab_ids(questions)) if which == "ab" else {q["id"] for q in questions}
    data = load_results(version)
    todo = [q for q in questions if q["id"] in wanted and q["id"] not in data["results"]]
    if which == "ab":   # mix in-scope and out-of-scope, so a short test run sees both kinds
        inside = [q for q in todo if q["type"] != "out-of-scope"]
        outside = [q for q in todo if q["type"] == "out-of-scope"]
        todo = [q for pair in zip(inside, outside) for q in pair] + inside[len(outside):] + outside[len(inside):]
    todo = todo[:limit] if limit else todo
    print(f"Prompt {version}: {len(todo)} questions to answer = about {len(todo)} Groq requests "
          f"(already answered: {len(data['results'])}).")
    if not todo:
        return
    client, store = get_client(), get_store(DEFAULT_METHOD, get_embeddings())
    for n, q in enumerate(todo, start=1):
        time.sleep(ANSWER_PAUSE)
        start = time.perf_counter()
        try:
            with tracing_context(tags=["eval"], metadata={"source": "final-eval",
                                                          "variant": version,
                                                          "question_id": q["id"]}):
                result = answer(q["question"], client=client, store=store, prompt_version=version)
        except RateLimitError as e:
            print(f"\nGroq limit reached after {n - 1} answers ({e.__class__.__name__}). "
                  "Saved. Run the same command again later to continue.")
            return
        data["results"][q["id"]] = {
            "id": q["id"], "type": q["type"], "question": q["question"],
            "expected": {k: q[k] for k in ("doc_ids", "title", "article", "answer_quote")},
            "answer": result["answer"], "model_answer": result["model_answer"],
            "sources": [{k: s[k] for k in ("number", "doc_id", "title", "article", "text")}
                        for s in result["sources"]],
            "measured": measure(q, result, time.perf_counter() - start),
            "answered_at": datetime.datetime.now().isoformat(timespec="seconds")}
        save_results(version, data)
        print(f"{n:3}/{len(todo)} {q['id']} answered "
              f"({data['results'][q['id']]['measured']['seconds']} s)")
    print(f"\nDone. {len(data['results'])} answers saved in {results_file(version)}")


# ---------- step 2: the judge grades ----------

def judge_message(r):
    expected = r["expected"]
    parts = [f"QUESTION: {r['question']}",
             f"TYPE: {'out-of-scope' if r['type'] == 'out-of-scope' else 'in-scope'}"]
    if r["type"] != "out-of-scope":
        parts.append(f"EXPECTED: {expected['title']} - {expected['article']}\n"
                     f"Expected quote: {expected['answer_quote']}")
        parts.append("SOURCES:\n" + "\n\n".join(
            f"[{s['number']}] {s['title']} - {s['article'] or 'no article number'}\n{s['text']}"
            for s in r["sources"]))
    parts.append(f"ANSWER:\n{r['answer']}")
    return "\n\n".join(parts)


def parse_judgement(text, out_of_scope):
    """Read the judge's JSON. Returns {criterion: {"score", "reason"}} or raises ValueError."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("no JSON in the judge's reply")
    raw = json.loads(match.group(0))
    wanted = OUT_OF_SCOPE_CRITERIA if out_of_scope else CRITERIA
    scores = {}
    for name in CRITERIA:
        item = raw.get(name)
        if name not in wanted or not isinstance(item, dict) or item.get("score") is None:
            if name in wanted:
                raise ValueError(f"missing score for {name}")
            scores[name] = None
            continue
        score = int(item["score"])
        if not 1 <= score <= 5:
            raise ValueError(f"score out of range for {name}: {score}")
        scores[name] = {"score": score, "reason": str(item.get("reason", ""))}
    return scores


def _judge_trace_outputs(response):
    usage = response.usage
    return {"choices": [{"message": {"role": "assistant",
                                     "content": response.choices[0].message.content}}],
            "usage_metadata": {"input_tokens": usage.prompt_tokens,
                               "output_tokens": usage.completion_tokens,
                               "total_tokens": usage.total_tokens}}


@traceable(run_type="llm", name="Judge", metadata={"ls_provider": "groq"},
           process_inputs=lambda i: {"messages": i.get("messages")},
           process_outputs=_judge_trace_outputs)
def call_judge(client, messages, no_thinking):
    add_trace_metadata(ls_model_name=JUDGE_MODEL)
    extra = {"reasoning_effort": "none"} if no_thinking else {}
    return client.chat.completions.create(model=JUDGE_MODEL, messages=messages, temperature=0,
                                          max_tokens=800, **extra)


def wait_seconds(error):
    """How long Groq asks us to wait after a limit error (None = a daily limit: stop)."""
    headers = getattr(getattr(error, "response", None), "headers", {}) or {}
    value = headers.get("retry-after")
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return 30
    return seconds if seconds <= MAX_WAIT else None


def judge_step(version):
    data = load_results(version)
    todo = [r for r in data["results"].values() if r.get("judge_version") != JUDGE_VERSION]
    print(f"Prompt {version}: {len(todo)} answers to judge with {JUDGE_MODEL} "
          f"(its own Groq limit; the chatbot's requests are not used).")
    client, no_thinking = get_client(), True
    for n, r in enumerate(todo, start=1):
        messages = [{"role": "system", "content": JUDGE_PROMPT},
                    {"role": "user", "content": judge_message(r)}]
        for attempt in range(4):
            time.sleep(JUDGE_PAUSE)
            try:
                with tracing_context(tags=["eval"], metadata={"source": "judge", "variant": version,
                                                              "question_id": r["id"]}):
                    response = call_judge(client, messages, no_thinking)
                reply = response.choices[0].message.content or ""
                r["judge"] = parse_judgement(reply, r["type"] == "out-of-scope")
                r["judge_version"] = JUDGE_VERSION
                r["judge_tokens"] = {"input": response.usage.prompt_tokens,
                                     "output": response.usage.completion_tokens}
                break
            except BadRequestError as e:
                if no_thinking and "reasoning" in str(e).lower():
                    no_thinking = False          # this model has no "thinking off" switch
                    continue
                raise
            except RateLimitError as e:
                wait = wait_seconds(e)
                if wait is None:
                    print(f"\nJudge limit reached after {n - 1} answers. Saved. Run again later.")
                    return
                print(f"   per-minute limit: waiting {wait:.0f} s")
                time.sleep(wait)
            except (ValueError, json.JSONDecodeError) as e:
                print(f"   {r['id']}: unreadable judge reply ({e}), trying again")
        else:
            print(f"   {r['id']}: no valid judgement after 4 tries, skipped for now")
            continue
        save_results(version, data)
        scores = " ".join(f"{k[:5]}={v['score']}" for k, v in r["judge"].items() if v)
        print(f"{n:3}/{len(todo)} {r['id']} {scores}")
    judged = sum(r.get("judge_version") == JUDGE_VERSION for r in data["results"].values())
    print(f"\nDone. {judged}/{len(data['results'])} answers judged.")


# ---------- report ----------

def summarise(rows):
    """Averages for a group of results."""
    out = {"n": len(rows)}
    if not rows:
        return out
    m = [r["measured"] for r in rows]
    out["seconds"] = mean(x["seconds"] for x in m)
    out["chars"] = mean(x["chars"] for x in m)
    out["words"] = mean(x["words"] for x in m)
    out["length"] = {k: sum(x["length"] == k for x in m) for k in ("short", "medium", "long")}
    for key in ("input_tokens", "output_tokens", "reasoning_tokens"):
        values = [x[key] for x in m if x.get(key) is not None]
        out[key] = mean(values) if values else None
    for key in ("right_doc_given", "article_named_by_model", "article_named", "citations_valid",
                "said_not_found", "scope_message"):
        values = [x[key] for x in m if x.get(key) is not None]
        out[key] = (sum(values), len(values))
    judged = [r["judge"] for r in rows if r.get("judge_version") == JUDGE_VERSION]
    out["judged"] = len(judged)
    for c in CRITERIA:
        values = [j[c]["score"] for j in judged if j.get(c)]
        out[c] = mean(values) if values else None
    return out


def print_summary(title, s):
    def f(x, d=1):
        return "-" if x is None else f"{x:.{d}f}"
    print(f"\n{title}  ({s['n']} answers, {s.get('judged', 0)} judged)")
    if not s["n"]:
        return
    print("  judge (1-5): " + "  ".join(f"{c} {f(s[c], 2)}" for c in CRITERIA))
    print(f"  time {f(s['seconds'], 2)} s | length {f(s['chars'], 0)} chars, {f(s['words'], 0)} words "
          f"| short/medium/long {s['length']['short']}/{s['length']['medium']}/{s['length']['long']}")
    print(f"  tokens: input {f(s['input_tokens'], 0)}, output {f(s['output_tokens'], 0)}, "
          f"reasoning {f(s['reasoning_tokens'], 0)}")
    print("  " + " | ".join(f"{k} {a}/{b}" for k in ("right_doc_given", "article_named_by_model", "article_named",
                                                       "citations_valid", "said_not_found",
                                                       "scope_message")
                            for a, b in [s[k]] if b))


def report():
    questions = load_questions()
    ab = set(ab_ids(questions))
    versions = [v for v in PROMPTS if results_file(v).exists()]
    if not versions:
        print("No results yet.")
        return
    for v in versions:
        rows = list(load_results(v)["results"].values())
        print(f"\n===== Prompt {v}: {len(rows)}/{len(questions)} questions =====")
        print_summary("In-scope (human rights)", summarise([r for r in rows if r["type"] != "out-of-scope"]))
        print_summary("Out-of-scope", summarise([r for r in rows if r["type"] == "out-of-scope"]))
    if len(versions) > 1:
        print("\n===== A/B: the same 30 questions =====")
        for v in versions:
            rows = [r for i, r in load_results(v)["results"].items() if i in ab]
            print_summary(f"Prompt {v} - in-scope", summarise([r for r in rows if r["type"] != "out-of-scope"]))
            print_summary(f"Prompt {v} - out-of-scope", summarise([r for r in rows if r["type"] == "out-of-scope"]))


def refresh(version):
    """Answers saved before the "Sources cited" line existed: add it and measure again (no API)."""
    from generation import cited_articles_line
    questions = {q["id"]: q for q in load_questions()}
    data = load_results(version)
    changed = 0
    for r in data["results"].values():
        if "model_answer" in r:
            continue
        r["model_answer"] = r["answer"]
        line = cited_articles_line(r["answer"], r["sources"])
        r["answer"] = f"{r['answer']}\n\n{line}" if line else r["answer"]
        old = r["measured"]
        result = {"answer": r["answer"], "model_answer": r["model_answer"], "sources": r["sources"],
                  "usage": {k: old.get(k) for k in ("input_tokens", "output_tokens",
                                                     "reasoning_tokens", "groq_seconds")}}
        r["measured"] = measure(questions[r["id"]], result, old["seconds"])
        changed += 1
    save_results(version, data)
    print(f"Prompt {version}: {changed} saved answers updated with the 'Sources cited' line.")


# ---------- LangSmith ----------

def setup():
    client = Client()
    if client.has_dataset(dataset_name=DATASET):
        print(f"Dataset '{DATASET}' already exists. Nothing to do.")
        return
    questions = load_questions()
    dataset = client.create_dataset(DATASET, description="Lexag final test: 99 generated human "
                                    "rights questions + 15 out-of-scope questions.")
    client.create_examples(dataset_id=dataset.id, examples=[
        {"inputs": {"question": q["question"], "id": q["id"]},
         "outputs": {k: q[k] for k in ("type", "doc_ids", "title", "article", "answer_quote")}}
        for q in questions])
    print(f"Created dataset '{DATASET}' with {len(questions)} questions.")


def upload(version):
    """Send the saved answers and scores to LangSmith as one experiment. No Groq requests."""
    saved = load_results(version)["results"]
    examples = [e for e in Client().list_examples(dataset_name=DATASET)
                if e.inputs["id"] in saved
                and saved[e.inputs["id"]].get("judge_version") == JUDGE_VERSION]
    if not examples:
        raise SystemExit("Nothing judged yet for this version.")

    def target(inputs):
        r = saved[inputs["id"]]
        return {"answer": r["answer"], "measured": r["measured"], "judge": r["judge"]}

    def scores(outputs):
        results = [{"key": c, "score": v["score"], "comment": v["reason"]}
                   for c, v in outputs["judge"].items() if v]
        m = outputs["measured"]
        results += [{"key": "seconds", "score": m["seconds"]}, {"key": "chars", "score": m["chars"]}]
        return {"results": results}

    print(f"Uploading {len(examples)} judged answers for prompt {version} (no Groq requests).")
    evaluate(target, data=examples, evaluators=[scores], experiment_prefix=f"final-{version}",
             metadata={"prompt_version": version, "judge_model": JUDGE_MODEL,
                       "judge_version": JUDGE_VERSION}, max_concurrency=0)


def status():
    questions = load_questions()
    print(f"{len(questions)} questions ({sum(q['type'] == 'out-of-scope' for q in questions)} "
          f"out-of-scope). A/B set: {len(ab_ids(questions))} questions.")
    for v in PROMPTS:
        if results_file(v).exists():
            rows = load_results(v)["results"].values()
            print(f"  prompt {v}: {len(rows)} answered, {sum(r.get('judge_version') == JUDGE_VERSION for r in rows)} judged by {JUDGE_VERSION}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:] or ["status"]
    if args[0] == "answer" and len(args) in (3, 4) and args[2] in ("ab", "all"):
        answer_step(args[1], args[2], int(args[3]) if len(args) == 4 else None)
    elif args[0] == "judge" and len(args) == 2:
        judge_step(args[1])
    elif args[0] == "report":
        report()
    elif args[0] == "refresh" and len(args) == 2:
        refresh(args[1])
    elif args[0] == "setup":
        setup()
    elif args[0] == "upload" and len(args) == 2:
        upload(args[1])
    elif args[0] == "status":
        status()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
