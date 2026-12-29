from unittest.mock import patch

import numpy as np
import pytest

from skimmer.audio import RATE, AllStar, DirectFeed, EchoLink, Recording, overs, wav
from skimmer.speech import OpenAISpeech


def test_file_and_silence(tmp_path):
    path = tmp_path / "silence.wav"
    path.write_bytes(wav(np.zeros(8000), rate=8000))
    samples = Recording(path).read()
    assert len(samples) == RATE
    assert list(overs(samples)) == []


@pytest.mark.parametrize("source", [EchoLink, AllStar, DirectFeed])
def test_disabled(source):
    with pytest.raises(NotImplementedError):
        source().read()


def test_missing_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError):
        OpenAISpeech()


def test_api(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "mock")
    with patch("openai.OpenAI") as client:
        create = client.return_value.audio.transcriptions.create
        create.return_value.text = " 9V1ABC "
        assert OpenAISpeech().transcribe(np.zeros(RATE)) == "9V1ABC"
        args = create.call_args.kwargs
        assert args["model"] == "gpt-4o-transcribe"
        assert args["file"][1][:4] == b"RIFF"
        assert len(args["file"][1]) == 44 + RATE * 2
