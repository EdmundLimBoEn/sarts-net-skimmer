"""Segment mono PCM on public player transitions, then compare speech to the sender."""

import re
from dataclasses import dataclass
from time import perf_counter

import numpy as np

from .audio import RATE, overs
from .calls import Match, extract
from .pipeline import Over
from .quality import flag
from .speech import Transcriber

FRAME = RATE // 10


@dataclass(frozen=True)
class Sender:
    call: str
    dmr: str


def sender(tg: int, lines: list[str], card: str) -> Sender | None:
    # Only the source field can establish the DMR ID, never a talker alias or master.
    source, destination, contact = lines
    if destination and str(tg) not in re.findall(r"\d+", destination):
        return None
    number = re.search(r"\b\d{4,8}\b", source)
    for label in (source, card, contact if number else ""):
        callsign = re.search(
            r"\b(?=[A-Z0-9]*\d)[A-Z0-9]{2,7}[A-Z](?:/[A-Z0-9]+)?\b", label.upper()
        )
        if callsign:
            return Sender(callsign[0], number[0] if number else "")
    return Sender("", number[0]) if number else None


@dataclass
class Transmission:
    start: float
    samples: np.ndarray
    sender: Sender | None


class Splitter:
    def __init__(self):
        self.frames = []
        self.active = None
        self.position = 0
        self.quiet = 0
        self.stopped = 0

    def finish(self):
        if not self.frames:
            return None
        result = Transmission(
            (self.position - len(self.frames) * FRAME) / RATE,
            np.concatenate(self.frames),
            self.active,
        )
        self.frames = []
        self.active = None
        self.quiet = self.stopped = 0
        return result

    def feed(self, samples: np.ndarray, current: Sender | None) -> Transmission | None:
        ended = None
        if self.active and current:
            different = any(
                a and b and a != b
                for a, b in [
                    (self.active.dmr, current.dmr),
                    (self.active.call, current.call),
                ]
            )
            if different or self.stopped:
                ended = self.finish()
        if current:
            self.active = Sender(
                current.call or (self.active.call if self.active else ""),
                current.dmr or (self.active.dmr if self.active else ""),
            )
        self.stopped = self.stopped + 1 if self.active and not current else 0
        audible = np.max(np.abs(samples)) > 0.002
        self.quiet = 0 if audible else self.quiet + 1
        if audible or self.active or self.frames:
            self.frames.append(samples)
        self.position += FRAME
        # Leave a short tail for browser playback latency after the page goes idle.
        if (
            self.stopped >= 4
            or (not self.active and self.quiet >= 12)
            or len(self.frames) >= 1800
        ):
            return self.finish()
        return ended


def attribute(source: Sender | None, heard: list[Match], bridges: set[str]):
    bridges = bridges | {"9V1RS", "525001"}
    call = source.call if source else ""
    dmr = source.dmr if source else ""
    bridge = bool(
        call
        and call.split("/")[0] in bridges
        or dmr
        and (dmr in bridges or len(dmr) == 6)
    )
    if bridge:
        heard = [h for h in heard if h.call not in bridges and h.call != call]
    if bridge or not call:
        status = "bridge" if bridge else "speech"
    elif not heard:
        status = "network"
    else:
        status = "confirmed" if any(h.call == call for h in heard) else "different"
    primary = (
        call if call and not bridge else (heard[0].call if len(heard) == 1 else "")
    )
    return {"primary": primary, "call": call, "dmr": dmr, "status": status}, heard


def recognize(
    tx: Transmission, engine: Transcriber, known: set[str], bridges: set[str]
):
    if tx.sender:
        parts = [(0, tx.samples)]
    else:
        parts = overs(tx.samples)
    results = []
    for offset, samples in parts:
        begin = perf_counter()
        text = engine.transcribe(samples) if np.max(np.abs(samples)) > 0.002 else ""
        text = text.strip()
        if not text:
            continue
        reason = flag(text)
        meta, hits = attribute(
            tx.sender, [] if reason else extract(text, known), bridges
        )
        if reason:
            meta["flag"] = reason
        results.append(
            Over(
                tx.start + offset,
                len(samples) / RATE,
                text,
                hits,
                perf_counter() - begin,
                b"",
                meta,
            )
        )
    return results
