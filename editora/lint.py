"""Plain-language review notes and phrase lint.

The rubric here is independently written. It does not implement or reproduce an
external checklist. The checks flag wording for human review; they do not detect
AI authorship, conceal AI origin, or replace any KDP AI-content disclosure.
"""
import re

EDITING_RUBRIC = (
    "Prefer direct, plain wording and concrete verbs.",
    "Remove filler, inflated claims, stock marketing language, and repetitive transitions.",
    "Keep sentence rhythm natural without forcing variety.",
    "Preserve meaning, facts, numbers, names, attributions, cautions, and the intended tone.",
    "Do not add claims or describe or disguise AI origin.",
)

PATTERNS = {
    "stock word": r"\b(delve|tapestry|testament|vibrant|seamless(?:ly)?|game-changer|unlock the (?:power|secrets)|embark on|navigate the)\b",
    "contrast staging": r"\bnot just\b.{0,60}\bbut\b|\bit'?s not\b.{0,40}\bit'?s\b",
    "sales filler": r"\b(ultimate guide|perfect for everyone|take your .* to the next level)\b",
    "emdash": "\u2014",
    "chat leftover": r"\b(as an ai|i hope this helps|certainly!|here is the)\b",
}


def lint(text):
    out = []
    for name, pattern in PATTERNS.items():
        for match in re.finditer(pattern, text, re.I):
            out.append((name, match.group(0), max(0, match.start() - 20),
                        text[max(0, match.start() - 20):match.end() + 20].replace("\n", " ")))
    return out
