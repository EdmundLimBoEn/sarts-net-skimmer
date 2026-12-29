from collections.abc import Iterator
from dataclasses import dataclass
from time import perf_counter

from .audio import RATE, Input, overs, wav
from .calls import Match, extract
from .speech import Transcriber


@dataclass
class Over:
    start: float
    duration: float
    text: str
    calls: list[Match]
    latency: float
    clip: bytes
    network: dict[str, str] | None = None


def analyze(
    source: Input, engine: Transcriber, known: set[str], gap_ms: int = 950
) -> Iterator[Over]:
    for start, samples in overs(source.read(), gap_ms):
        before = perf_counter()
        text = engine.transcribe(samples)
        latency = perf_counter() - before
        yield Over(
            start,
            len(samples) / RATE,
            text,
            extract(text, known),
            latency,
            wav(samples),
        )
