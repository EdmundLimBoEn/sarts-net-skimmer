"""Labeled, invented traffic. Ground truth stays outside the recognizer."""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import onnxruntime as ort
from piper_tts import PiperVoice, SynthesisConfig
from piper_tts.config import PiperConfig

from .audio import wav

VOICES = Path.home() / ".cache" / "sarts-net-skimmer"
SCOT = "en_GB-alba-medium"
US = "en_US-ljspeech-high"
MALE = "en_US-hfc_male-medium"
HZ = 22050


@dataclass(frozen=True)
class Line:
    voice: str
    snr: int | None
    call: str | None
    words: str


SCRIPT = [
    Line(
        SCOT,
        None,
        "9V1RS",
        "Good evening Singapore, this is nine Victor one Romeo Sierra, calling the net.",
    ),
    Line(
        US,
        20,
        "9V1ABC",
        "Net control, nine Victor one Alpha Bravo Charlie checking in from the east side. Over.",
    ),
    Line(
        SCOT,
        15,
        "9M2DX",
        "This is nine Mike two Delta X-ray from Johor. You're five and nine here.",
    ),
    Line(
        US, None, "K0EDL", "Good copy. Kilo zero Echo Delta Lima, back to net control."
    ),
    Line(
        MALE,
        16,
        "YB1XYZ",
        "Yankee Bravo one X-ray Yankee Zulu, listening from Jakarta. Over.",
    ),
    Line(SCOT, 12, None, "Okay lah, all copied. Any more stations for the net?"),
    Line(
        US,
        10,
        "9V1QT",
        "Good evening, nine Victor one Quebec Tango. Rain is quite heavy here, over.",
    ),
    Line(MALE, None, "9V1LM", "This is nine V one L M, checking in from the west."),
    Line(
        SCOT,
        17,
        "VK3ABC",
        "Victor Kilo three Alpha Bravo Charlie. Thanks for the report, cheers.",
    ),
    Line(US, None, None, "Signal is five by seven. Please go ahead with your traffic."),
    Line(
        MALE,
        13,
        "9M4BN",
        "Net control, nine Mike four Bravo November, mobile. Back to you.",
    ),
    Line(
        US,
        18,
        "9V1SK",
        "Nine Victor one Sierra Kilo, no traffic tonight. Seventy three.",
    ),
]


EXTRA = [
    Line(
        MALE,
        14,
        "9V1JK",
        "Hello net control. Nine Victor one Juliet Kilo, checking in from Tampines.",
    ),
    Line(
        SCOT,
        None,
        "9W2FT",
        "Good afternoon, nine Whiskey two Foxtrot Tango here, over.",
    ),
    Line(US, 11, "9V1BP", "Nine V one B P, portable on the hill. Can you hear me?"),
    Line(MALE, 18, None, "Can hear you lah, five nine plus. Go ahead please."),
    Line(
        US, None, "YB2AR", "Yankee Bravo two Alpha Romeo from Indonesia. Good evening."
    ),
    Line(
        SCOT, 12, "9V1ZW", "Last call from nine Victor one Zulu Whiskey. Back to you."
    ),
]


def voice(name: str) -> PiperVoice:
    settings = ort.SessionOptions()
    settings.intra_op_num_threads = 2
    settings.inter_op_num_threads = 1
    path = VOICES / f"{name}.onnx"
    config = PiperConfig.from_dict(
        json.loads(path.with_suffix(".onnx.json").read_text())
    )
    if config.sample_rate != HZ:
        raise ValueError("Expected a 22.05 kHz voice")
    return PiperVoice(
        ort.InferenceSession(str(path), settings, providers=["CPUExecutionProvider"]),
        config,
    )


def recording(script: list[Line]) -> tuple[bytes, list[tuple[float, float]]]:
    ort.set_seed(17)
    rng = np.random.default_rng(17)
    gap = np.zeros(round(1.6 * HZ), dtype=np.float32)
    parts = [gap]
    intervals = []
    offset = len(gap)
    voices = {}
    for line in script:
        if line.voice not in voices:
            voices[line.voice] = voice(line.voice)
        config = SynthesisConfig(length_scale=rng.uniform(0.94, 1.06))
        chunks = voices[line.voice].synthesize(line.words, syn_config=config)
        samples = np.concatenate([chunk.audio_float_array for chunk in chunks])
        spectrum = np.fft.rfft(samples)
        freq = np.fft.rfftfreq(len(samples), 1 / HZ)
        spectrum[(freq < 280) | (freq > 3400)] = 0
        samples = np.fft.irfft(spectrum, n=len(samples))
        if line.snr:
            sigma = samples.std() / 10 ** (line.snr / 20)
            samples += rng.normal(0, sigma, len(samples))
        parts.extend([samples, gap])
        intervals.append((offset / HZ, (offset + len(samples)) / HZ))
        offset += len(samples) + len(gap)
    return wav(np.concatenate(parts), HZ), intervals
