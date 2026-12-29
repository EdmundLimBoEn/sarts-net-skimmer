# Net skimmer

A receive-only log for Singapore Amateur Radio Transmitting Society (SARTS) repeater net recordings.

## Operating constraints

- Receive only. Never transmit, key up, send audio to a radio or use PTT. There is no TX path.
- Never log in to EchoLink as bare K0EDL. Edmund uses it himself. EchoLink limits simultaneous use of a call sign and allows one login per public IP, so a home node could also clash.
- EchoLink 9V1RS-R #288051, AllStar 557661 and the direct stream are inert stubs. Do not connect to either network. A feed from the repeater owners or a separately validated K0EDL-L remains undecided.
- Local transcription runs on CPU. Only explicitly selecting OpenAI STT should upload speech to the transcription API. Use recordings you have permission to process.

## Development

Use Python 3.12 and uv. Run `uv sync --locked` and `uv run pytest`. The first local transcription downloads the faster-whisper model.
