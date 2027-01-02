# Net skimmer

A receive-only log for Singapore Amateur Radio Transmitting Society (SARTS) repeater nets. The browser updates every two seconds. File sessions can play recorded clips. Opt-in Hoseline sessions show only transcripts and metadata.

## Operating constraints

- Receive only. Never transmit, key up, send audio to a radio or use PTT. There is no TX path.
- Live listening is off by default. Use only the public Hoseline player. AllStar and the direct feed remain disabled. Do not relay traffic or connect to other radio networks.
- Use authorized recordings. Only explicitly selecting OpenAI uploads clips to the [transcription API](https://developers.openai.com/api/docs/guides/speech-to-text/). Never publish the web service outside the tailnet.

## Run a recording

Use Python 3.12, uv and Bun. From the repository root run

```sh
uv sync --locked
bun install --frozen-lockfile
bun run build
uv run python -m skimmer serve --file /path/to/net.wav --start 2027-01-01T20:00:00
```

Open http://127.0.0.1:8793/. WAV, FLAC, MP3, Ogg and M4A recordings are decoded in memory. Without an explicit start, times are relative to session launch. Naive timestamps use Singapore time. Silero VAD estimates over boundaries from pauses (`--gap-ms 950`) and caps segments at 180 seconds. A long pause may split a transmission and a short turnaround may combine two.

The default is faster-whisper `small.en` on three CPU threads, quantized to int8. First use downloads the model. Choose `--backend base.en` for speed or `--backend openai` for live API transcription of each recorded over. The app reads `OPENAI_API_KEY` from the environment or the single assignment in `~/.config/sarts-net-skimmer/openai.env` (mode 600). The user service loads the same optional file. Keep it outside the checkout.

Edit [known-calls.txt](known-calls.txt) or select a private list with `--calls`. The seeds are examples. [Regional prefix checks](https://www.itu.int/gladapp/Allocation/CallSigns) cover a subset of ITU allocations, not proof of assignment or speaker identity. Match scores are heuristics. Only a unique one-letter substitution within a three-letter suffix suggests a correction. The UI preserves what was heard.

## Demo and retention

On a Linux host with Tailscale and user systemd, run `./deploy/install.sh`. It builds a separate copy in `~/.local/share/sarts-net-skimmer`, caches the models and enables the service. The demo regenerates four short synthetic overs in memory on each start. It binds only to the local Tailscale IPv4 address on port 8793. Access relies on tailnet permissions. Run the installer again to update it.

The session lasts until the server exits. Stopping it drops all in-memory clips and transcripts. Use `--retain-seconds 600` to expire individual clips sooner. Run `uv run python -m skimmer purge` to drop playback immediately for the whole service session, including subsequent overs. For a foreground process send SIGUSR1 or stop it. Purging leaves caller-owned input files and any copies already obtained by clients or the API provider outside its scope.

## Optional Hoseline input

Use the [public TG 525 player](https://hose.brandmeister.network/?subscribe=525) for a private, approved listening session. Check [the policy notes](docs/HOSELINE.md) first. After the regular setup above, install PulseAudio and its utilities on Linux, cache Chromium and the local model, then run one command at a time.

```sh
uv run playwright install chromium
uv run python -c 'from skimmer.speech import Local; Local()'
# Offline test needs the demo voices from docs/VERIFICATION.md
uv run python -m skimmer serve --source hoseline --tg 525 --dry-run
# Explicit live session, three minutes
uv run python -m skimmer serve --source hoseline --tg 525 --seconds 180
```

The default web address is loopback. Omit `--seconds` to listen until Ctrl+C. A timed run closes the browser and sink, leaving the text log until you stop the process. Use repeated `--bridge` options for known gateway calls or numeric IDs. No live audio is saved or exposed for playback. The installed demo stays on synthetic recordings.

See [verification and voice credits](docs/VERIFICATION.md) and [draft copy](docs/NEW-STRINGS.md).

### Live transcript quality

Silero VAD gates local decoding. Empty results are discarded. Suspected boilerplate and loops stay in the text log for review under **Show flagged overs** and do not seed calls. Trustworthy speech can still be misclassified, especially through a noisy bridge.

The [ITU call sign series](https://www.itu.int/en/ITU-R/terrestrial/fmd/Pages/call_sign_series.aspx) include DA–DR for Germany and G for the UK. “Delta Golf 1 Sierra Romeo” gives DG1SR because Delta is part of a valid prefix. G1SR would omit a spoken letter. Neither reading establishes an assignment.

Within a live session, a unique longer call can complete a short suffix or a missing leading 9. A damaged numeric prefix can match a previously or subsequently heard call only with both outer digits and all three phonetic suffix letters. New conflicting evidence can undo a guess. The original text stays unchanged. The bridge call and ID identify the source only. Multiple spoken calls leave the primary operator unknown.
