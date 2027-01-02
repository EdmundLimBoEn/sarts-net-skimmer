from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
import pytest

from skimmer.calls import extract
from skimmer.live import Sender, Transmission, recognize
from skimmer.server import SGT, Session
from skimmer.speech import Local


def replay(*texts):
    session = Session(datetime.now(SGT), False, None)
    session.live = {"tg": 525}
    engine = Mock()
    tx = Transmission(0, np.ones(1600), Sender("9V1RS", "525001"))
    for text in texts:
        engine.transcribe.return_value = text
        for over in recognize(tx, engine, set(), set()):
            session.add(over)
    return session.rows


@pytest.mark.parametrize(
    "text",
    [
        "Thank you for watching.",
        "Microsoft Office Word Document MSWordDoc Word.Document.8",
        "For more information, please visit www.fema.gov.",
        "Subs by www.zeoranger.co.uk",
        "Singapore, " * 50,
        "Thank you. " * 10,
        "T-" * 120 + " back to UWL in 91Q3 91SA",
    ],
)
def test_hidden(text):
    (row,) = replay("  ", text)
    assert row["network"]["flag"] and not row["calls"]
    assert row["text"] == text.strip()


@pytest.mark.parametrize(
    "text",
    [
        "Thank you. Thank you. Thank you. Definitely. Definitely I remembered.",
        "Thank you for watching PSL here and I can hear you on your 9 might be slash call sign.",
        "QQQQQ, 9V1, Golf Charlie, 9V1, Golf Charlie, over.",
        "Thank you Singapore, thank you Singapore. This is Delta",
    ],
)
def test_visible(text):
    (row,) = replay(text)
    assert "flag" not in row["network"]


@pytest.mark.parametrize(
    ("text", "call"),
    [
        ("9V1 Sierra Alpha", "9V1SA"),
        ("nine vee one Sierra Alfa", "9V1SA"),
        ("9M2 Romeo Tango Xray", "9M2RTX"),
        ("Niner Mike Two Romeo Tango X-ray", "9M2RTX"),
        ("Delta Golf 1 Sierra Romeo", "DG1SR"),
        ("Golf 1 Sierra Romeo", "G1SR"),
        ("Kilo Juliett 7 Lima Romeo Hotel", "KJ7LRH"),
        ("Kilo Juliet seven Lima Romeo Hotel", "KJ7LRH"),
    ],
)
def test_spoken(text, call):
    assert [h.call for h in extract(text, set())] == [call]
    assert extract("Thank you Singapore", set()) == []


def test_session():
    rows = replay(
        "Mike to Romeo Tango Xray",
        "9M, 2 Romeo Tango.",
        "9V1 Sierra",
        "9-1-2 Romeo Tango Xray",
        "992, Romeo, Tango Xray",
        "9.2 Romeo Tango Xray",
        "9V1RS 9M2RTX",
        "9V1SA 9V1S",
    )
    for row in rows:
        assert row["network"]["status"] == "bridge"
        assert not row["peaks"]
        assert len(row["calls"]) == 1
    assert [r["network"]["primary"] for r in rows] == [
        "9M2RTX",
        "9M2RTX",
        "9V1SA",
        "9M2RTX",
        "9M2RTX",
        "9M2RTX",
        "9M2RTX",
        "9V1SA",
    ]
    assert rows[0]["calls"][0]["heard"] == "M2RTX"
    assert replay("9V1S", "9V1SA", "9V1SB")[0]["network"]["primary"] == "9V1S"
    assert not replay("9.2 Romeo Tango Xray")[0]["calls"]
    assert not replay("9V1RS")[0]["network"]["primary"]


def test_decoder():
    with patch("skimmer.speech.WhisperModel"):
        engine = Local()
    decode = engine.model.transcribe
    assert engine.transcribe(np.zeros(16000, dtype=np.float32)) == ""
    decode.assert_not_called()
    decode.return_value = (
        [
            SimpleNamespace(text="noise", no_speech_prob=0.85, avg_logprob=-1),
            SimpleNamespace(text="bad", no_speech_prob=0.2, avg_logprob=-1.5),
            SimpleNamespace(text="9V1SA", no_speech_prob=0.1, avg_logprob=-0.25),
        ],
        None,
    )
    with patch("skimmer.speech.overs", return_value=[(0, np.ones(16000))]):
        assert engine.transcribe(np.ones(16000)) == "9V1SA"
    assert decode.call_args.kwargs["condition_on_previous_text"] is False
