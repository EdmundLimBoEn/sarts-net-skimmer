# Net skimmer

A receive-only log for Singapore Amateur Radio Transmitting Society (SARTS) repeater net recordings. A browser polls every two seconds for new overs, Singapore times, suggested call signs, transcripts and playable clips.

## Operating constraints

- Receive only. Never transmit, key up, send audio to a radio or use PTT. There is no TX path.
- Never log in to EchoLink as bare K0EDL. Edmund uses it himself. EchoLink limits simultaneous use of a call sign and allows one login per public IP, so a home node on edserve could also clash.
- EchoLink 9V1RS-R #288051, AllStar 557661 and the direct stream are inert stubs. Do not connect to EchoLink or AllStar. A direct feed from the owners or a separately validated K0EDL-L remains undecided.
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

## Future feed

Once the feed is approved, implement the read side in [audio.py](skimmer/audio.py). Supply finite mono 16 kHz float32 windows, preserve sample offsets and carry the unfinished over between windows before passing completed speech to the existing transcriber. The current pipeline reads one finite file. Keep the source free of radio control or audio output methods.

See [verification and voice credits](docs/VERIFICATION.md) and [draft copy](docs/NEW-STRINGS.md).
