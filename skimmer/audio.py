"""Receive-only sources and segmentation. Sample offsets use mono 16 kHz audio."""

import wave
from collections.abc import Iterator
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Protocol

import av
import numpy as np
from faster_whisper.vad import get_speech_timestamps

RATE = 16000


class Input(Protocol):
    def read(self) -> np.ndarray:
        """Return a finite recording as normalized mono float32 samples."""
        ...


@dataclass
class Recording:
    file: Path | BytesIO

    def read(self) -> np.ndarray:
        resampler = av.AudioResampler(format="s16", layout="mono", rate=RATE)
        pcm = BytesIO()
        with av.open(self.file, options={"protocol_whitelist": "file"}) as media:
            if media.format.name not in {
                "wav",
                "mp3",
                "flac",
                "ogg",
                "mov,mp4,m4a,3gp,3g2,mj2",
            }:
                raise ValueError("Choose a WAV, MP3, FLAC, Ogg or M4A recording.")
            for frame in media.decode(audio=0):
                for mono in resampler.resample(frame):
                    pcm.write(mono.to_ndarray().tobytes())
            for mono in resampler.resample(None):
                pcm.write(mono.to_ndarray().tobytes())
        return np.frombuffer(pcm.getbuffer(), dtype=np.int16).astype(np.float32) / 32768


class DisabledInput:
    def read(self) -> np.ndarray:
        raise NotImplementedError("Live reception is disabled. Choose a recording.")


class EchoLink(DisabledInput):
    """9V1RS-R #288051. No login or connection."""


class AllStar(DisabledInput):
    """Node 557661. No connection."""


class DirectFeed(DisabledInput):
    """Reserved for an owner-provided stream. No URL accepted."""


def wav(samples: np.ndarray, rate: int = RATE) -> bytes:
    out = BytesIO()
    with wave.open(out, "wb") as file:
        file.setparams((1, 2, rate, 0, "NONE", ""))
        file.writeframes((samples.clip(-1, 1) * 32767).astype("<i2").tobytes())
    return out.getvalue()


def overs(samples: np.ndarray, gap_ms: int = 950) -> Iterator[tuple[float, np.ndarray]]:
    if not samples.size:
        return
    for segment in get_speech_timestamps(
        samples,
        min_silence_duration_ms=gap_ms,
        threshold=0.18,
        neg_threshold=0.09,
        speech_pad_ms=650,
        min_speech_duration_ms=250,
        max_speech_duration_s=180,
    ):
        start = segment["start"]
        yield start / RATE, samples[start : segment["end"]]
