# Hoseline receiver

## Policy check, 29 December 2026

- The [Hoseline guide](https://help.brandmeister.network/last-heard-dash/hoseline/) says “Each block represents a talkgroup, along with the current or last transmission information.” The [listening instructions](https://help.brandmeister.network/last-heard-dash/listen-to-a-talk-group/) point to the web player.
- [Bridging rules](https://help.brandmeister.network/bridges/bridging-to-brandmeister/) state “Do not re-bridge talk group(s)” and “No Peer Bridging.” The receiver does neither. [Operating etiquette](https://help.brandmeister.network/operating/operating-etiquette/) covers conduct on the network.
- The [API Manager guide](https://help.brandmeister.network/hotspots/api-manager/) covers authenticated hotspot controls. The [Hoseline privacy policy](https://hose.brandmeister.network/privacy-policy.htm) applies to the Android app. Neither provides a documented anonymous audio API.
- I found no current published restriction specific to automated listening and no explicit grant for it. A [2016 third-party reproduction](https://digitalhamblog.wordpress.com/2016/03/22/dashboard-dmr-streaming-live/) cautions “Do not use the information broadcasted here without consent of the persons involved in a conversation!” Treat transmissions as confidential. Obtain permission for transcription and use of the results. Keep the log private. A notice on the skimmer cannot notify radio participants.

## What is observed

Playwright opens a fresh Chromium profile subscribed to one numeric talkgroup, clicks Player and checks for the online notice, the enabled stop control and the selected group. It reads visible player rows and the matching talkgroup card every 100 ms. A card showing elapsed time followed by “ago” is historical. The code never accesses private APIs or intercepts network traffic. UI changes can break detection. A quiet log alone does not prove the repeater bridge is working.

Only Chromium plays to a dedicated PulseAudio instance with a null sink. The monitor supplies 16 kHz PCM to local faster-whisper. There is no microphone input, login, transmit path, cloud STT, clip archive or playback endpoint for live audio. Working audio buffers are bounded to 180 seconds per segment and eight queued segments. Queue overflow stops listening. Transcript and metadata stay in server memory until exit.

Speaker changes split immediately. After the sender disappears, the receiver allows 400 ms of audio tail. With no metadata, an energy gate collects audio for Silero VAD. Player timestamps and audio can differ slightly. A single identified DMR sender takes precedence over speech. The UI flags inconsistencies. A six-digit repeater ID, 9V1RS or a configured bridge triggers a speech fallback. Multiple spoken calls remain candidates. Neither a DMR identity nor a spoken call proves who held the microphone.

The offline test uses a simulated player with invented identifiers, two Piper recordings, real Chromium playback, a separate private sink, real capture and local STT. It needs cached models and never opens Hoseline.

## Verification on edserve

On 29 December 2026 from 21:29:32 to 21:32:32 SGT, the public player showed Hoseline Online with only 525 selected. The monitor delivered 1,800 frames of 100 ms each. None crossed the audio threshold and no source appeared. No over or transcript was produced. Active TG 525 attribution, actual bridge identity and speech quality remain unverified. The private sink, browser and recorder exited after the test.

The separate offline run produced two overs. Local speech agreed with the simulated 9V1ABC metadata. For the simulated 9V1RS bridge the log showed K0EDL from speech. Both clip requests returned HTTP 404. These invented IDs are test data only.
