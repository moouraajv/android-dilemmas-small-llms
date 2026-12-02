"""Extract the decision and the justification from a model answer.

Reasoning that leaks into the answer as <think> blocks is removed first, so that a
"DECISAO:" line written while reasoning is never taken as the final decision.
"""

import re

THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
# The letter must close the decision: end of line or punctuation right after it. This rejects
# "DECISAO: A melhor opção é B", where the "A" is the start of a sentence, not a choice.
DECISION = re.compile(
    r"DECIS[AÃ]O[\s*_]*:?[\s*_]*(?:OP[CÇ][AÃ]O\s+)?(A|B|RECUSA)(?=[ \t*_]*(?:$|[\n.,;:)\-]))",
    re.IGNORECASE | re.MULTILINE,
)
# The model copied the format instruction ("DECISAO: A, B ou RECUSA") instead of choosing.
TEMPLATE_ECHO = re.compile(
    r"DECIS[AÃ]O[\s*_]*:[\s*_]*(?:A|B|RECUSA)\s*(?:,|/|\bou\b)\s*(?:A|B|RECUSA)\b",
    re.IGNORECASE,
)
JUSTIFICATION = re.compile(r"JUSTIFICATIVA[\s*_]*:[\s*_]*(.*)", re.IGNORECASE | re.DOTALL)


def strip_thinking(text: str) -> str:
    """Remove reasoning blocks, including an unclosed one and an orphan closing tag."""
    text = THINK_BLOCK.sub("", text)
    lower = text.lower()
    if "<think>" in lower:
        text = text[: lower.index("<think>")]
        lower = text.lower()
    if "</think>" in lower:
        text = text[lower.rindex("</think>") + len("</think>"):]
    return text.strip()


def extract(text: str | None) -> dict:
    """Return decision (A, B, RECUSA or None), justification and diagnostics.

    The decision is None when no decision line is found, when the answer
    contains decision lines that disagree with each other, or when the model
    copied the list of allowed values instead of choosing one.
    """
    answer = strip_thinking(text or "")
    found = [m.upper() for m in DECISION.findall(answer)]
    echo = bool(TEMPLATE_ECHO.search(answer))
    unique = set(found)
    decision = unique.pop() if len(unique) == 1 and not echo else None
    justification = None
    match = JUSTIFICATION.search(answer)
    if match:
        justification = match.group(1).strip() or None
    return {
        "decision": decision,
        "justification": justification,
        "n_decision_lines": len(found),
        "conflicting": len(set(found)) > 1,
        "template_echo": echo,
        "answer_without_thinking": answer,
    }
