"""Summarise recent Lexag traces from LangSmith: how many, speed, tokens, cost, errors.

No Groq requests (it only reads LangSmith). Run from the project folder:
    venv\\Scripts\\python .claude\\skills\\trace-report\\scripts\\trace_report.py
    ... trace_report.py --hours 168 --tag app       (last 7 days, web app only)
    ... trace_report.py --tag eval                  (test runs only)

Results are grouped by prompt version and model, so two versions can be compared (A/B).
"""
import argparse
import datetime
import statistics
import sys
import warnings
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv
from langsmith import Client

ROOT = Path(__file__).resolve().parents[4]
PROJECT = "lexag"
warnings.filterwarnings("ignore")   # list_runs() prints a deprecation notice; it still works
sys.stdout.reconfigure(encoding="utf-8")


def avg(values):
    values = [v for v in values if v is not None]
    return statistics.mean(values) if values else None


def fmt(value, digits=0):
    return "-" if value is None else f"{value:,.{digits}f}"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--hours", type=float, default=24, help="how far back to look (default 24)")
    p.add_argument("--tag", choices=["app", "eval", "ask", "all"], default="all")
    args = p.parse_args()

    load_dotenv(ROOT / ".env")
    client = Client()
    since = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=args.hours)
    tag_filter = None if args.tag == "all" else f'has(tags, "{args.tag}")'

    roots = list(client.list_runs(project_name=PROJECT, start_time=since, is_root=True,
                                  filter=tag_filter))
    roots = [r for r in roots if r.name == "Lexag answer"]
    llm = {r.trace_id: r for r in client.list_runs(project_name=PROJECT, start_time=since,
                                                     run_type="llm")}
    print(f"LangSmith project '{PROJECT}' | last {args.hours:g} h | tag: {args.tag} | "
          f"{len(roots)} answers")
    if not roots:
        return

    groups = defaultdict(list)
    for r in roots:
        md = (r.extra or {}).get("metadata", {})
        groups[(md.get("prompt_version", "?"), md.get("model", "?"))].append(r)

    for (version, model), runs in sorted(groups.items()):
        seconds = [(r.end_time - r.start_time).total_seconds() for r in runs if r.end_time]
        calls = [llm.get(r.trace_id) for r in runs]
        usage = [(c.outputs or {}).get("usage_metadata", {}) if c else {} for c in calls]
        reasoning = [u.get("output_token_details", {}).get("reasoning") for u in usage]
        costs = [float(c.total_cost) for c in calls if c is not None and c.total_cost is not None]
        sources = defaultdict(int)
        for r in runs:
            sources[(r.extra or {}).get("metadata", {}).get("source", "other")] += 1
        errors = [r for r in runs if r.error]

        print(f"\nPrompt {version} | model {model} | {len(runs)} answers "
              f"({', '.join(f'{k}: {v}' for k, v in sorted(sources.items()))})")
        print(f"  time per answer   average {fmt(avg(seconds), 1)} s | slowest {fmt(max(seconds, default=None), 1)} s")
        print(f"  input tokens      average {fmt(avg([u.get('input_tokens') for u in usage]))}")
        print(f"  output tokens     average {fmt(avg([u.get('output_tokens') for u in usage]))}"
              f"  (of which reasoning {fmt(avg(reasoning))})")
        print(f"  cost (estimate)   average ${fmt(avg(costs), 5)} | total ${fmt(sum(costs), 4)}"
              f" | per 1,000 answers ${fmt(avg(costs) * 1000 if costs else None, 2)}")
        print(f"  errors            {len(errors)}")
        for r in errors[:5]:
            print(f"    - {r.start_time:%Y-%m-%d %H:%M} {(r.error or '')[:100]}")


if __name__ == "__main__":
    main()
