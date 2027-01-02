"""Normalize common English radio spellings before checking regional prefixes."""

import re
from dataclasses import dataclass
from pathlib import Path
from string import ascii_uppercase

PREFIX = r"(?:9V[01]|9[MW]\d|Y[B-H]\d|J[A-S]\d|V[KRU]\d|HS\d|E2\d|DU\d|BV\d|ZL\d|[KNW]\d|A[A-L]\d|[KNW][A-Z]\d|D[A-R]\d|[GM]\d)"
CALL = re.compile(rf"({PREFIX})([A-Z]{{1,3}})")
PHONETICS = "alpha bravo charlie delta echo foxtrot golf hotel india juliett kilo lima mike november oscar papa quebec romeo sierra tango uniform victor whiskey xray yankee zulu"
DIGITS = "zero one two three four five six seven eight nine"
SYMBOLS = {
    **dict(zip(PHONETICS.split(), ascii_uppercase, strict=True)),
    **dict(zip(DIGITS.split(), "0123456789", strict=True)),
    "alfa": "A",
    "juliet": "J",
    "whisky": "W",
    "mic": "M",
    "fox": "F",
    "victah": "V",
    "viktor": "V",
    "victa": "V",
    "vee": "V",
    "kay": "K",
    "wun": "1",
    "fower": "4",
    "niner": "9",
    "tree": "3",
    "fife": "5",
    "ait": "8",
    "oh": "0",
    "won": "1",
    "too": "2",
    "to": "2",
    "for": "4",
    "ate": "8",
}


@dataclass(frozen=True)
class Match:
    call: str
    confidence: float
    heard: str


def roster(path: Path) -> set[str]:
    calls = {
        line.partition("#")[0].strip().upper() for line in path.read_text().splitlines()
    }
    calls.discard("")
    if any(not CALL.fullmatch(c) for c in calls):
        raise ValueError("Check the prefixes and spelling in the known calls file.")
    return calls


def validate(candidate: str, known: set[str]) -> Match | None:
    parts = CALL.fullmatch(candidate)
    if not parts:
        return None
    if candidate in known:
        return Match(candidate, 0.98, candidate)
    prefix, suffix = parts.groups()
    if len(suffix) == 3:
        close = [
            c
            for c in known
            if c.startswith(prefix)
            and len(c) == len(candidate)
            and sum(a != b for a, b in zip(c, candidate)) == 1
        ]
        if len(close) == 1:
            return Match(close[0], 0.65, candidate)
    return Match(candidate, 0.8 if len(suffix) > 1 else 0.55, candidate)


def symbol(token: str) -> str:
    if CALL.fullmatch(token.upper()):
        return token.upper()
    # Some recognizers join digit and phonetic groups into one word.
    if any(c.isdigit() for c in token):
        parts = re.findall(r"[0-9]+|[A-Z]?[a-z]+|[A-Z]", token)
        return "".join(SYMBOLS.get(part.lower(), part.upper()) for part in parts)
    if token.lower() in SYMBOLS:
        return SYMBOLS[token.lower()]
    if len(token) == 1 or (token.isupper() and len(token) <= 3):
        return token.upper()
    return ""


def extract(text: str, known: set[str]) -> list[Match]:
    text = re.sub(r"(?<![a-z])x[ -]ray\b", " xray", text, flags=re.IGNORECASE)
    text = re.sub(r"\bfox[ -]trot\b", "foxtrot", text, flags=re.IGNORECASE)
    # Keep compact calls atomic so a rejected prefix cannot yield a valid substring.
    words = re.findall("[a-zA-Z0-9]+", text)
    tokens = [symbol(t) for t in words]
    found = {}
    i = 0
    while i < len(tokens):
        candidate = ""
        best = None
        for j in range(i, min(i + 7, len(tokens))):
            if not tokens[j]:
                break
            candidate += tokens[j]
            hit = validate(candidate, known)
            if hit:
                best = hit, j + 1
                if i == j and (
                    j + 1 == len(words) or words[j + 1].lower() not in SYMBOLS
                ):
                    break
        if best:
            hit, i = best
            if hit.call not in found or hit.confidence > found[hit.call].confidence:
                found[hit.call] = hit
        else:
            i += 1
    return list(found.values())


# Recover a missing or misheard letter only with a complete phonetic suffix
# and matching digits from an independently heard call in this session.
FRAGMENT = re.compile(
    r"\b(9[ .-]*(?:[0-9][ .-]*)?[0-9])\b[ ,.-]+"
    r"([a-z]+)[ ,.-]+([a-z]+)[ ,.-]+(x[ -]ray|[a-z]+)\b",
    re.IGNORECASE,
)


def fragments(text: str) -> list[str]:
    result = []
    for prefix, *words in FRAGMENT.findall(text):
        letters = [SYMBOLS.get(re.sub("[ -]", "", w.lower()), "") for w in words]
        if all(letter.isalpha() for letter in letters):
            result.append(re.sub(r"\D", "", prefix) + "".join(letters))
    return result


def resolve(hits: list[Match], partials: list[str], seen: set[str]) -> list[Match]:
    result = {}
    for hit in hits:
        options = {c for c in seen if c.startswith(hit.call) or c == "9" + hit.call}
        fullest = {
            c
            for c in options
            if not any(
                c != other and (other.startswith(c) or other == "9" + c)
                for other in options
            )
        }
        if len(fullest) == 1 and hit.call not in fullest:
            hit = Match(fullest.pop(), 0.55, hit.heard)
        if hit.call not in result or hit.confidence > result[hit.call].confidence:
            result[hit.call] = hit
    for part in partials:
        options = [c for c in seen if c[0] == part[0] and c.endswith(part[-4:])]
        if len(options) == 1:
            result.setdefault(options[0], Match(options[0], 0.5, part))
    return list(result.values())
