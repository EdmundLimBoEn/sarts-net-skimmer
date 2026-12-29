from datetime import datetime
from unittest.mock import Mock

import numpy as np
import pytest

from skimmer.__main__ import main
from skimmer.calls import extract
from skimmer.live import (
    FRAME,
    Sender,
    Splitter,
    Transmission,
    attribute,
    recognize,
    sender,
)
from skimmer.server import SGT, Session

A = Sender("9V1ABC", "5250001")
B = Sender("9M2DX", "5020001")
TONE = np.full(FRAME, 0.25, dtype=np.float32)
ZERO = np.zeros(FRAME, dtype=np.float32)


def test_visible_labels_and_talkgroup_isolation():
    assert sender(525, ["5250001", "525", "9V1ABC (Test)"], "") == A
    assert sender(525, ["9V1ABC (5250001)", "TG 525", ""], "") == A
    assert sender(525, ["5250001", "525", "DMR 9999999"], "9V1ABC (Test)") == A
    assert sender(525, ["5250001", "5250", "9V1ABC"], "9V1ABC") is None
    assert sender(525, ["", "", ""], "") is None
    assert sender(525, ["", "", ""], "9M2DX (Test)") == Sender("9M2DX", "")


def test_back_to_back_senders_split_without_silence():
    split = Splitter()
    for frame in (ZERO, ZERO):
        assert split.feed(frame, None) is None
    for frame in (TONE, ZERO, TONE):
        assert split.feed(frame, A) is None
    first = split.feed(-TONE, B)
    assert first.sender == A and first.start == 0.2
    np.testing.assert_array_equal(first.samples, np.concatenate([TONE, ZERO, TONE]))
    second = split.finish()
    assert second.sender == B and second.start == 0.5
    np.testing.assert_array_equal(second.samples, -TONE)


def test_stop_and_rapid_rekey_same_station():
    split = Splitter()
    split.feed(TONE, Sender("", A.dmr))
    assert split.feed(TONE, A) is None
    assert split.feed(ZERO, None) is None
    first = split.feed(TONE, A)
    assert first.sender == A and len(first.samples) == 3 * FRAME
    for _ in range(3):
        assert split.feed(ZERO, None) is None
    assert split.feed(ZERO, None).sender == A
    assert split.finish() is None


def test_network_wins_disagreement_and_live_audio_never_reaches_log():
    engine = Mock()
    engine.transcribe.return_value = "Nine Mike two Delta X-ray, over"
    (row,) = recognize(Transmission(0, TONE, A), engine, set(), set())
    assert row.network["primary"] == "9V1ABC"
    assert row.network["status"] == "different"
    assert row.calls[0].call == "9M2DX"
    assert not row.clip
    log = Session(datetime.now(SGT), False, None)
    log.live = {"tg": 525}
    row.clip = b"unexpected data"
    log.add(row)
    assert not log.clips and not log.rows[0]["peaks"]


@pytest.mark.parametrize(
    "source",
    [Sender("9V1RS", "5251000"), Sender("G1XX", "525001"), Sender("", "5251234")],
)
def test_repeater_not_attributed_to_person(source):
    bridges = {"9V1RS", "5251234"}
    meta, hits = attribute(source, extract("9V1RS this is K0EDL", set()), bridges)
    assert meta["status"] == "bridge" and meta["primary"] == "K0EDL"
    assert [hit.call for hit in hits] == ["K0EDL"]
    assert attribute(source, [], bridges)[0]["primary"] == ""


def test_fallback_and_crosscheck():
    spoken = extract("9V1A Bravo Charlie", set())
    meta, _ = attribute(None, spoken, set())
    assert meta["status"] == "speech" and meta["primary"] == "9V1ABC"
    assert attribute(A, spoken, set())[0]["status"] == "confirmed"
    assert attribute(A, [], set())[0]["status"] == "network"


@pytest.mark.parametrize(
    "flags", ["--backend openai", "--retain-seconds 60", "--tg 0", "--file net.wav"]
)
def test_reject_invalid_combinations(flags, monkeypatch):
    monkeypatch.setattr(
        "sys.argv",
        ["skimmer", "serve", "--source", "hoseline", "--tg", "525", *flags.split()],
    )
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2


def test_rendered_player_rejects_history_and_other_groups():
    from pathlib import Path

    from playwright.sync_api import Error, sync_playwright

    from skimmer.hoseline import READ_PLAYER

    with sync_playwright() as pw:
        if not Path(pw.chromium.executable_path).exists():
            pytest.skip("Install Chromium to run the offline page test")
        with pw.chromium.launch(channel="chromium") as browser:
            page = browser.new_page(offline=True)
            page.set_content("""
                <div id="topplayer-menu"><button aria-label="Stop player"></button>
                <span class="MuiChip-label">525</span><p></p><p></p><p></p></div>
                <div class="MuiCard-root"><p>5250</p><p>00:04</p><p>Other</p><p>9M2DX</p></div>
                <div class="MuiCard-root"><p>525</p><p id="timer">00:12 ago</p>
                  <p>Singapore</p><p>9V1ABC (Test)</p><p>Some alias</p><p>1234</p></div>
            """)
            assert sender(525, *page.evaluate(READ_PLAYER, "525")) is None
            page.locator("#timer").evaluate("e => e.textContent='00:03 '")
            assert sender(525, *page.evaluate(READ_PLAYER, "525")) == Sender(
                "9V1ABC", ""
            )
            page.locator("#topplayer-menu p").first.evaluate(
                "e => e.textContent='5250001'"
            )
            assert sender(525, *page.evaluate(READ_PLAYER, "525")) == A
            page.locator("#topplayer-menu").evaluate(
                """e=>e.insertAdjacentHTML('beforeend','<span class="MuiChip-label">91</span>')"""
            )
            with pytest.raises(Error, match="selected talkgroup"):
                page.evaluate(READ_PLAYER, "525")
