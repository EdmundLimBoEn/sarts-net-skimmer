import os
from typing import Protocol

import numpy as np
from faster_whisper import WhisperModel

from .audio import wav

PROMPT = "Singapore amateur radio repeater net. Stations check in using call signs, digits and the NATO phonetic alphabet. Net control, over."


class Transcriber(Protocol):
    def transcribe(self, samples: np.ndarray) -> str: ...


class Local:
    def __init__(self, model: str = "small.en"):
        self.model = WhisperModel(
            model, device="cpu", compute_type="int8", cpu_threads=3
        )

    def transcribe(self, samples: np.ndarray) -> str:
        segments, _ = self.model.transcribe(
            samples,
            language="en",
            initial_prompt=PROMPT,
            beam_size=3,
            temperature=0,
            condition_on_previous_text=False,
        )
        return " ".join(s.text.strip() for s in segments).strip()


class OpenAISpeech:
    def __init__(self):
        from openai import OpenAI

        if not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError("Set OPENAI_API_KEY or select the local backend.")
        self.client = OpenAI(timeout=45, max_retries=1)

    def transcribe(self, samples: np.ndarray) -> str:
        result = self.client.audio.transcriptions.create(
            model="gpt-4o-transcribe",
            language="en",
            prompt=PROMPT,
            file=("over.wav", wav(samples), "audio/wav"),
        )
        return result.text.strip()
