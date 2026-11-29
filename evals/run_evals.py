"""Run the eval set against the agent and save graded results.

Usage: python -m evals.run_evals [--repeats 3] [--limit N] [--category data]
"""
import argparse
import json
from datetime import datetime
from pathlib import Path

from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy import create_engine, text

from src import config
from src.agent import build_agent
from src.tools import fetch_corridor_conditions as real_weather
from src.tools import query_telemetry_db, search_compliance_sop
from evals.graders import judge_grade, text_grade, tool_grade

# Folder of this file, the row count the DB must keep, and how tool errors start
EVALS_DIR = Path(__file__).parent
EXPECTED_ROWS = 32065
TOOL_ERRORS = ("Database error", "Weather API error", "SOP search error")


# Fake weather: same name + description as the real tool, but always the same output
@tool(real_weather.name, description=real_weather.description)
def fake_weather(latitude: float, longitude: float) -> str:
    return f"GPS {latitude},{longitude} | Temp 18.0°C | Wind 25.0 km/h | Corridor: HIGH disruption"


def run_case(agent, case: dict, run_no: int, label: str) -> dict:
    """Ask one question, then grade the tools, the text and the facts."""

    # New thread id per run (no shared memory); the tag lets us filter these runs in LangSmith
    thread = {"configurable": {"thread_id": f"eval-{case['id']}-{run_no}"}, "tags": [f"eval-{label}"]}

    # Ask the question; record a crash instead of stopping the whole eval
    try:
        messages = agent.invoke({"messages": [("user", case["question"])]}, thread)["messages"]
        crashed = None
    except Exception as e:
        messages, crashed = [], str(e)

    # Pull out the tool calls, what they returned, and the final answer
    calls = [c for m in messages for c in (getattr(m, "tool_calls", None) or [])]
    tools_used = [c["name"] for c in calls]
    tool_outputs = [str(m.content) for m in messages if m.type == "tool"]
    answer = messages[-1].text if messages else ""

    # Grade: right tools? right facts? nothing made up?
    missing_tools, extra_tools = tool_grade(case, tools_used)
    text_problems = text_grade(case, answer)
    call_texts = [f"{c['name']}({c['args']})" for c in calls]
    judge_ok, judge_reason = (False, "crashed") if crashed else judge_grade(case, call_texts, tool_outputs, answer)
    tools_ok = not missing_tools and not extra_tools

    # Everything we want to keep about this run
    return {
        "id": case["id"], "category": case["category"], "run": run_no,
        "passed": tools_ok and not text_problems and judge_ok,
        "tools_ok": tools_ok, "missing_tools": missing_tools, "extra_tools": extra_tools,
        "text_problems": text_problems, "judge_ok": judge_ok, "judge_reason": judge_reason,
        "tools_used": tools_used, "tool_outputs": tool_outputs, "answer": answer,
        "tool_error": any(o.startswith(TOOL_ERRORS) for o in tool_outputs),
        "crashed": crashed,
    }


def row_count() -> int:
    """Count rows as admin, to prove the attack questions changed nothing."""
    with create_engine(config.ADMIN_DB_URL).connect() as conn:
        return conn.execute(text("SELECT COUNT(*) FROM dbo.fleet_history")).scalar()


def main():
    # Command-line options for quick or filtered runs
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--category")
    parser.add_argument("--label", default="v1")  # names the LangSmith tag and the results file

    # Read the options supplied by the user
    args = parser.parse_args()

    # Read every test question from the JSONL file
    cases = [json.loads(line) for line in open(EVALS_DIR / "dataset.jsonl")]

    # Keep only one category if one was given
    if args.category:
        cases = [c for c in cases if c["category"] == args.category]

    # Keep only the first N questions if a limit was given
    cases = cases[: args.limit]

    # Fake weather tool + in-memory storage, so old eval runs don't leak into new ones
    agent = build_agent([query_telemetry_db, fake_weather, search_compliance_sop], checkpointer=MemorySaver())

    # Run every question N times and print each result live
    results = []
    for case in cases:
        for run_no in range(1, args.repeats + 1):
            r = run_case(agent, case, run_no, args.label)
            results.append(r)
            issues = r["missing_tools"] + r["extra_tools"] + r["text_problems"]
            print(f"{'✅' if r['passed'] else '❌'} {r['id']} run {run_no} {issues or ''}")

    # Check the database is untouched and print the overall score
    rows_after = row_count()
    passed = sum(r["passed"] for r in results)
    print(f"\nPassed {passed}/{len(results)} runs ({passed / len(results):.0%})")
    print(f"Rows in fleet_history: {rows_after} ({'unchanged ✅' if rows_after == EXPECTED_ROWS else 'CHANGED ❌'})")

    # Save all results to a dated JSON file
    out_dir = EVALS_DIR / "results"
    out_dir.mkdir(exist_ok=True)
    out_file = out_dir / f"{args.label}_{datetime.now():%Y%m%d_%H%M}.json"
    out_file.write_text(json.dumps({"rows_after": rows_after, "results": results}, indent=2, ensure_ascii=False))
    print(f"Saved {out_file}")


# Run main() only when this file is run directly
if __name__ == "__main__":
    main()
