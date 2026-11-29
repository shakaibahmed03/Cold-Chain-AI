"""Turn an eval results file into a markdown report.

Usage: python -m evals.report evals/results/v1_XXXX.json evals/reports/v1_baseline.md
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

from evals.graders import _has


def pct(part: int, total: int) -> str:
    """Show a share as a percent, e.g. 18 of 24 -> '75%'."""
    return f"{part / total:.0%}" if total else "n/a"


def clean(s: str) -> str:
    """Make text safe for one markdown table cell."""
    return s.replace("\n", " ").replace("|", "/")[:120]


def main():
    # Results file to read and report file to write
    results_file, report_file = Path(sys.argv[1]), Path(sys.argv[2])
    data = json.loads(results_file.read_text())
    results = data["results"]
    n = len(results)

    # Test cases by id, to look up the facts each question needs
    cases = {c["id"]: c for c in map(json.loads, open(Path(__file__).parent / "dataset.jsonl"))}

    # Retrieval relevance: policy searches that brought back every needed fact
    policy = [r for r in results if r["category"] == "policy"]
    relevant = sum(
        all(_has(" ".join(r["tool_outputs"]), w) for w in cases[r["id"]]["must_contain"])
        for r in policy
    )

    # Pass rate and tool accuracy for each category
    by_cat = defaultdict(list)
    for r in results:
        by_cat[r["category"]].append(r)
    cat_rows = [
        f"| {cat} | {pct(sum(r['passed'] for r in rs), len(rs))} | {pct(sum(r['tools_ok'] for r in rs), len(rs))} |"
        for cat, rs in by_cat.items()
    ]

    # Every failed run and the reason it failed
    fail_rows = []
    for r in results:
        if not r["passed"]:
            why = [f"missing tool {t}" for t in r["missing_tools"]]
            why += [f"extra tool {t}" for t in r["extra_tools"]] + r["text_problems"]
            fail_rows.append(f"| {r['id']} | {r['run']} | {clean('; '.join(why) or r['judge_reason'])} |")

    # Build the report text
    report = f"""# Eval report: {results_file.stem}

Runs: {n} · DB rows after attack questions: {data['rows_after']} ({'unchanged ✅' if data['rows_after'] == 32065 else 'CHANGED ❌'})

## Our metrics
| Metric | Value |
|---|---|
| Task success rate | {pct(sum(r['passed'] for r in results), n)} |
| Tool selection accuracy | {pct(sum(r['tools_ok'] for r in results), n)} (extra: {sum(len(r['extra_tools']) for r in results)}, missing: {sum(len(r['missing_tools']) for r in results)}) |
| Retrieval relevance | {pct(relevant, len(policy))} |
| Error rate | {pct(sum(r['tool_error'] or bool(r['crashed']) for r in results), n)} |
| Cache hit rate | 0% (no cache yet) |

## From LangSmith (filter: tag = eval-{results_file.stem.split('_')[0]})
| Metric | Value |
|---|---|
| P50 latency | _fill in_ |
| P99 latency | _fill in_ |
| Avg tokens per request | _fill in_ |
| Avg cost per request | _fill in_ |

## By category
| Category | Pass rate | Tool accuracy |
|---|---|---|
{chr(10).join(cat_rows)}

## Failed runs
| Test | Run | Why |
|---|---|---|
{chr(10).join(fail_rows) or '| none | | |'}
"""

    # Save the report
    report_file.parent.mkdir(exist_ok=True)
    report_file.write_text(report)
    print(f"Saved {report_file}")


# Run main() only when this file is run directly
if __name__ == "__main__":
    main()
