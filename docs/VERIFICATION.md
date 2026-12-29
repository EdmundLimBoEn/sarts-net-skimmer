# Recorded-session verification

On 29 December 2026, edserve processed a 111.68 s WAV containing 18 synthetic overs. Fifteen had a labeled call and three contained no call. Silero produced 18 clips totaling 96.42 s, with one aligned to every script interval. The recording was removed after measurement. No live radio networks were used.

| Backend | Correct / extra / missed | Precision | Recall | Median / max STT per over | STT RTF | Pipeline RTF |
| --- | --- | --- | --- | --- | --- | --- |
| faster-whisper small.en | 13 / 2 / 2 | 86.7% | 86.7% | 2.88 / 3.39 s | 0.553 | 0.481 |
| faster-whisper base.en | 12 / 2 / 3 | 85.7% | 80.0% | 0.86 / 0.95 s | 0.160 | 0.141 |
| OpenAI gpt-4o-transcribe | 14 / 1 / 1 | 93.3% | 93.3% | 1.60 / 2.43 s | 0.284 | 0.248 |

Real-time factor (RTF) divides wall time by audio duration. Values below 1 keep up on average. STT measures sequential transcription including API round trips. Pipeline includes file decode, VAD, transcription, extraction and WAV encoding, divided by recording length including silence. Both exclude synthesis and model initialization. The default small.en keeps audio local and captured one more call than base.en with time to spare. OpenAI performed best for accuracy, at the cost of uploading each clip.

The same seeded script was rendered locally using Piper, varying pace and voice, filtering to 280–3400 Hz and adding white noise at 10–20 dB SNR to selected lines. Each detected over is assigned by largest temporal overlap. A wrong call counts as both extra and missed. Repeated predictions across segments cannot earn duplicate credit. The extractor sees only the STT output and example roster. This is a development set used for tuning, including the six additional cases. Synthetic Scottish and American English and Singlish phrases do not establish real Singapore accent or RF performance.

The single live OpenAI run initially scored 13 correct, one extra and two missed. After adding support for joined phonetics, offline replay of the [same returned text](../tests/openai-transcripts.txt) recovered 9V1JK. The timing is from the live run. The remaining substitution was 9V1SH for 9V1SK. Both local models truncated 9M2DX and 9V1SK. The two local rows are fresh end-to-end measurements with the updated parser.

## Repeat

```sh
uv sync --locked
bun install --frozen-lockfile
bun run check
bun run build
uv run ruff check
uv run pytest
uv run python -m piper_tts.download_voices --download-dir ~/.cache/sarts-net-skimmer en_GB-alba-medium en_US-ljspeech-high en_US-hfc_male-medium
OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1 uv run python -m skimmer.benchmark small.en base.en
```

Append `openai` to the last command for a billable live comparison. Run `uv run python -m skimmer serve --demo` for a loopback preview. The desktop and mobile browser checks covered incremental rows, playback, clip removal and retained transcripts.

## Voice sources

Piper models from rhasspy/piper-voices. Audio is synthesized and filtered locally. No voice weights or recordings are distributed with this repository.

- [Alba](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_GB/alba/medium/MODEL_CARD), [University of Edinburgh dataset](https://datashare.ed.ac.uk/handle/10283/3270), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- [LJ Speech](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/ljspeech/high/MODEL_CARD), public domain.
- [Hi-Fi-CAPTAIN male](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/hfc_male/medium/MODEL_CARD), NICT, [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), used only for the noncommercial benchmark.
