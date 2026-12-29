from pathlib import Path

import pytest

from skimmer.benchmark import score
from skimmer.calls import Match, extract, roster
from skimmer.synthetic import EXTRA, SCRIPT


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("nine victor one alpha bravo charlie", ["9V1ABC"]),
        ("9v1abc calling 9M2DX", ["9V1ABC", "9M2DX"]),
        ("Nine vee won alfa bravo charlie lah", ["9V1ABC"]),
        ("Niner mike tree whiskey x-ray", ["9M3WX"]),
        ("9Victor1JulietKilo", ["9V1JK"]),
        ("9V1 ABC. Nine Victor 1 Alpha Bravo Charlie", ["9V1ABC"]),
        ("Yankee bravo two fox trot hotel", ["YB2FH"]),
        ("Kilo zero echo delta lima", ["K0EDL"]),
        ("9 Victor 1 Oscar, over", ["9V1O"]),
        ("9V1ABC I have no traffic", ["9V1ABC"]),
        ("9V2ABC, 9X9P, QQ2RT, 123456, 5 by 9", []),
        ("over to you, one two three, five nine plus", []),
    ],
)
def test_calls(text, expected):
    assert [hit.call for hit in extract(text, set())] == expected


def test_roster():
    known = {"9V1ABC"}
    assert extract("9V1ABC", known) == [Match("9V1ABC", 0.98, "9V1ABC")]
    assert extract("9V1ABD", known) == [Match("9V1ABC", 0.65, "9V1ABD")]
    assert extract("9V1ABD", known | {"9V1ABE"}) == [Match("9V1ABD", 0.8, "9V1ABD")]
    assert extract("9M1ABC", known)[0].call == "9M1ABC"
    assert extract("9X1ABC", known) == []


def test_scoring_penalizes_duplicates_and_wrong_overs():
    assert score(["A", "B", None], [(0, "A"), (0, "A"), (2, "B")]) == (1, 2, 1)


def test_recorded_openai_text():
    lines = Path(__file__).with_name("openai-transcripts.txt").read_text().splitlines()
    expected = [line.call for line in SCRIPT + EXTRA]
    known = roster(Path("known-calls.txt"))
    assert len(lines) == len(expected)
    predictions = [
        (i, hit.call) for i, text in enumerate(lines) for hit in extract(text, known)
    ]
    assert score(expected, predictions) == (14, 1, 1)
