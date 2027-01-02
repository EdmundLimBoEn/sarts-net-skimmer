import os
from pathlib import Path
from typing import Protocol

import numpy as np
from faster_whisper import WhisperModel

from .audio import overs, wav
from .calls import PHONETICS

PROMPT = "Singapore amateur radio repeater net. Stations check in using call signs, digits and the NATO phonetic alphabet. Net control, over."


class Transcriber(Protocol):
    def transcribe(self, samples: np.ndarray) -> str: ...


class Local:
    def __init__(self, model: str = "small.en", *, offline: bool = False):
        self.model = WhisperModel(
            model,
            device="cpu",
            compute_type="int8",
            cpu_threads=3,
            local_files_only=offline,
        )

    def transcribe(self, samples: np.ndarray) -> str:
        voiced = [chunk for _, chunk in overs(samples)]
        if not voiced:
            return ""
        segments, _ = self.model.transcribe(
            np.concatenate(voiced),
            language="en",
            initial_prompt=PROMPT
            + " "
            + PHONETICS.title()
            + ". Prefixes 9V1, 9M, 9W, YB, VK.",
            beam_size=3,
            temperature=0,
            condition_on_previous_text=False,
            no_speech_threshold=0.6,
            log_prob_threshold=-0.9,
        )
        return " ".join(
            s.text.strip()
            for s in segments
            if s.avg_logprob >= -1.2
            and not (s.no_speech_prob > 0.6 and s.avg_logprob < -0.9)
        ).strip()


KEY_FILE = Path.home() / ".config/sarts-net-skimmer/openai.env"


def api_key() -> str:
    key = os.environ.get("OPENAI_API_KEY")
    if not key and KEY_FILE.is_file():
        name, _, value = KEY_FILE.read_text().strip().partition("=")
        if name == "OPENAI_API_KEY" and "\n" not in value:
            key = value.strip()
    if not key:
        raise RuntimeError("Set OPENAI_API_KEY or select the local backend.")
    return key


class OpenAISpeech:
    def __init__(self):
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key(), timeout=45, max_retries=1)

    def transcribe(self, samples: np.ndarray) -> str:
        from openai import OpenAIError

        try:
            result = self.client.audio.transcriptions.create(
                model="gpt-4o-transcribe",
                language="en",
                prompt=PROMPT,
                file=("over.wav", wav(samples), "audio/wav"),
            )
        except OpenAIError as error:
            # API errors can include credential fragments. Never surface their body.
            code = getattr(error, "status_code", None)
            raise RuntimeError(
                f"Transcription failed (HTTP {code or 'unavailable'})."
            ) from None
        return result.text.strip()
