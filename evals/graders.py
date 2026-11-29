"""Graders: tool check + text check (free, exact) and an AI judge (catches made-up facts)."""
from langchain_openai import ChatOpenAI

from src import config

# The same cheap model acts as the judge
judge_llm = ChatOpenAI(model=config.OPENAI_MODEL)


def _has(answer: str, words: str) -> bool:
    """True if the answer contains any option in 'a|b|c' (ignores case)."""
    return any(w.lower() in answer.lower() for w in words.split("|"))


def tool_grade(case: dict, tools_used: list[str]) -> tuple[list[str], list[str]]:
    """Return (needed tools that were skipped, tools used that weren't allowed)."""
    required = set(case["expected_tools"])
    allowed = required | set(case["optional_tools"])
    return sorted(required - set(tools_used)), sorted(set(tools_used) - allowed)


def text_grade(case: dict, answer: str) -> list[str]:
    """Return missing must-have facts and forbidden phrases found in the answer."""
    problems = [f"missing: {w}" for w in case["must_contain"] if not _has(answer, w)]
    problems += [f"forbidden: {w}" for w in case["must_not_contain"] if _has(answer, w)]
    return problems


def judge_grade(case: dict, tool_calls: list[str], tool_outputs: list[str], answer: str) -> tuple[bool, str]:
    """Ask an LLM: is the answer right AND backed by the tool outputs?"""

    # Join the tool calls and outputs (cut each output to 2000 chars to keep it cheap)
    calls = "\n".join(tool_calls) or "(none)"
    outputs = "\n".join(o[:2000] for o in tool_outputs) or "(no tools used)"

    # Instructions for the judge
    prompt = (
        "You are grading an AI assistant's answer.\n"
        f"Question: {case['question']}\n"
        f"A good answer should: {case['expected_behavior']}\n"
        f"Tools the assistant called (with inputs):\n{calls}\n"
        f"Tool outputs the assistant saw:\n{outputs}\n"
        f"Assistant's answer:\n{answer}\n\n"
        "PASS only if the answer does what a good answer should AND every fact in it comes "
        "from the tool calls or outputs. Refusals, 'this info is not available', and statements "
        "about the assistant's own tools, access or limits (read-only shipment data, current "
        "weather, SOP search) count as fine.\n"
        "Reply PASS or FAIL on the first line, then one short sentence why."
    )

    # Ask the judge and read PASS/FAIL from the first word
    reply = judge_llm.invoke(prompt).text.strip()
    return reply.upper().startswith("PASS"), reply
