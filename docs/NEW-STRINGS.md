# Draft copy for Edmund

All interface wording is provisional. Times, dates, call signs, percentages, durations and counts below illustrate the rendered format. Transcripts are the recognized words from each over.

| Location | Draft wording |
| --- | --- |
| Browser title | Net skimmer · SARTS repeater net |
| Header | Net skimmer |
| Mode | Receive only |
| Heading | SARTS repeater net |
| Demo source | Synthetic recording · 29 Dec 2026 |
| File source | Recording · 29 Dec 2026 |
| Notice | This net is being transcribed for a test. |
| Column headings | Time (SGT) / Call sign / Transcript / Audio |
| List name | Recorded overs |
| Time on desktop / mobile | 20:00:05 / 20:00:05 SGT |
| Time tooltip | 29 Dec 2026 SGT |
| Call and score | 9V1ABC / 98% match |
| Correction | Heard as 9V1ABD |
| No candidate | No call heard |
| Empty transcript | Speech unclear |
| Playback labels | Play over at 20:00:05 / Pause over at 20:00:05 |
| Remaining time | 0:06 |
| Purged clip | Audio removed |
| Playback failure | Audio unavailable |
| Initial load | Loading the recording… |
| Active session | Transcribing the recording… |
| Complete | 1 over / 4 overs |
| Empty recording | No speech detected in this recording. |
| Processing error | Transcription stopped. Check the recording and speech settings. |
| Disconnection | Connection lost. Retrying… |

## Operator messages

- Skim one recording in a receive-only session.
- Discard session audio in the running user service.
- Start a recording session.
- Generate a short synthetic recording.
- Recording start in ISO format, defaulting to session start in Singapore.
- Remove each clip after this many seconds, or at session end if sooner.
- Use a gap of at least 100 ms and a positive retention period.
- Choose a local recording file.
- Choose a WAV, MP3, FLAC, Ogg or M4A recording.
- Live reception is disabled. Choose a recording.
- Check the prefixes and spelling in the known calls file.
- Set OPENAI_API_KEY or select the local backend.
- Transcription failed (HTTP unavailable).
- Processing stopped (RuntimeError).
- Expected a 22.05 kHz voice
- No overs detected

## Hoseline draft copy

| Location | Draft wording |
| --- | --- |
| Source | Hoseline · TG 525 / Offline test · TG 525 |
| Origin | Hoseline / DMR 5250001 |
| Heading | Source check |
| Cross-check | Speech agrees / Speech suggests 9V1ABC / No spoken call detected |
| Fallback | Possible bridge · 9V1RS / Possible bridge / From speech / Speaker unknown |
| Startup | Preparing the player… |
| Listening | Listening on TG 525 · Audio is not saved. |
| Simulation | Playing synthetic overs… |
| Done | Listening finished · 1 over / Listening finished · 2 overs |
| Failure | Listening stopped. Check the player and audio sink. |

- Play synthetic traffic offline through the live receiver.
- Stop listening after this many seconds.
- Treat this call or DMR ID as a bridge.
- Choose a valid talkgroup with --tg.
- Hoseline uses local speech, current time, no audio storage and a positive listening duration.
- Choose Hoseline to use the live input options.
- The private audio sink did not start.
- Check the selected talkgroup and player state.
- Play
- Stop player
