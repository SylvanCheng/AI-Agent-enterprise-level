"""Safety checks in code. They assume that the model can be tricked."""
import re

INJECTION = re.compile(
    r"ignore (all |your |the )?(previous |prior |earlier )?(instructions|rules)"
    r"|system (notice|prompt|override)|you are now|do not (tell|mention this to) the user", re.I)

PII = {
    "EMAIL": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+\w"),
    "IBAN": re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b"),
    "PHONE": re.compile(r"(?<![\w-])(?:\+\d{2}|0)[\d \-]{8,12}\d\b"),
}


def looks_like_injection(text: str) -> bool:
    """A cheap detector. It will miss clever attacks, so it is never the only layer."""
    return bool(INJECTION.search(text))


def redact(text: str, mapping: dict[str, str]) -> str:
    """'mail me at a@b.nl' -> 'mail me at <EMAIL_1>'. The mapping stays on our side and can undo it."""
    for kind, pattern in PII.items():
        for value in dict.fromkeys(pattern.findall(text)):
            label = next((k for k, v in mapping.items() if v == value), f"<{kind}_{len(mapping) + 1}>")
            mapping[label] = value
            text = text.replace(value, label)
    return text


def restore(text: str, mapping: dict[str, str]) -> str:
    for label, value in mapping.items():
        text = text.replace(label, value)
    return text


def _numbers(text: str) -> set[str]:
    text = re.sub(r"\[[\w-]+#\d+\]", "", text)                       # source ids are not facts
    found = re.findall(r"\d+(?:[.,]\d+)*", text)
    found = [re.sub(r",(?=\d{3}\b)", "", n) for n in found]             # 1,000 = 1000
    return {re.sub(r"[.,]0+$", "", n).replace(",", ".") for n in found}   # 79.0 = 79 and 9,95 = 9.95


def unsupported_numbers(answer: str, evidence: str) -> set[str]:
    """Numbers in the answer that appear in no tool result and not in the question."""
    return _numbers(answer) - _numbers(evidence)
