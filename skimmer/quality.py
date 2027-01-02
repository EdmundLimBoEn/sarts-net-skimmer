"""Text checks also usable on logs without audio or decoder scores."""

import re
import zlib

BOILERPLATE = re.compile(
    r"(?:thank(?: you|s) for (?:watching|your attention)"
    r"|(?:for more information,? please visit )?(?:www\.)?fema\.gov"
    r"|(?:subs|subtitles) by (?:www\.)?zeoranger\.(?:co\.uk|com)"
    r"|microsoft office word document\b.*"
    r"|nasa jet propulsion laboratory,? california institute of technology)[.!?]*",
    re.IGNORECASE,
)


def flag(text: str) -> str:
    if BOILERPLATE.fullmatch(text.strip()):
        return "Possible boilerplate"
    words = re.findall(r"\w+", text.casefold())
    # Require a dominant loop so repeated calls and conversational starts survive.
    for size in range(1, min(9, len(words) // 4 + 1)):
        repeated = sum(a == b for a, b in zip(words, words[size:]))
        if repeated >= 0.75 * len(words):
            return "Repetition"
    raw = " ".join(words).encode()
    if len(raw) > 2.4 * len(zlib.compress(raw)):
        return "High compression ratio"
    return ""
