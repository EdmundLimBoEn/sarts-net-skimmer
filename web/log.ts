import "./log.css";

type Over = {
  time: string;
  calls: { call: string; heard: string; confidence: number }[];
  text: string;
  peaks: number[];
  duration: number;
};
type Log = {
  session: string;
  demo: boolean;
  rows: Over[];
  status: "processing" | "complete" | "failed";
};
const get = (id: string) => document.getElementById(id)!;
function tag<K extends keyof HTMLElementTagNameMap>(
  name: K,
  value = "",
  className = "",
) {
  const node = document.createElement(name);
  node.textContent = value;
  node.className = className;
  return node;
}
const log = get("log");
let session = "";
let playing: HTMLAudioElement | undefined;
const clock = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Singapore",
  timeStyle: "medium",
});
const calendar = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Singapore",
  day: "numeric",
  month: "short",
  year: "numeric",
});
const minutes = (seconds: number) =>
  Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0");

function player(row: Over, index: number, when: string) {
  const player = tag("div", "", "player");
  if (!row.peaks.length) {
    player.textContent = "Audio removed";
    return player;
  }
  const sound = new Audio();
  sound.preload = "none";
  sound.src = "/audio/" + session + "/" + index + ".wav";
  const button = tag("button");
  const wave = tag("div", "", "wave");
  wave.setAttribute("aria-hidden", "true");
  const duration = tag("span", minutes(Math.round(row.duration)), "duration");
  const bars = row.peaks.map((peak) => {
    const bar = tag("i");
    bar.style.height =
      Math.max(2, Math.round(31 * Math.sqrt(peak / 100))) + "px";
    return bar;
  });
  wave.append(...bars);
  function updateButton() {
    button.setAttribute(
      "aria-label",
      (sound.paused ? "Play over at " : "Pause over at ") + when,
    );
    button.classList.toggle("playing", !sound.paused);
  }
  updateButton();
  sound.onplay = sound.onpause = updateButton;
  sound.ontimeupdate = () => {
    const position = sound.ended ? 0 : sound.currentTime / row.duration;
    bars.forEach((bar, i) =>
      bar.classList.toggle("elapsed", i < position * bars.length),
    );
    duration.textContent = minutes(Math.round(row.duration * (1 - position)));
  };
  button.onclick = async () => {
    if (!sound.paused) return sound.pause();
    playing?.pause();
    playing = sound;
    try {
      await sound.play();
    } catch {
      if (sound.error) player.textContent = "Audio unavailable";
    }
  };
  player.append(button, wave, duration, sound);
  return player;
}

function render(row: Over, index: number) {
  const li = tag("li", "", "grid");
  const when = clock.format(new Date(row.time));
  const time = tag("time", when);
  time.dateTime = row.time;
  time.title = calendar.format(new Date(row.time)) + " SGT";
  const calls = tag("div", "", "calls");
  for (const hit of row.calls) {
    const score = Math.round(hit.confidence * 100) + "% match";
    calls.append(tag("strong", hit.call), tag("small", score));
    if (hit.heard !== hit.call)
      calls.append(tag("small", "Heard as " + hit.heard));
  }
  if (!row.calls.length) calls.append(tag("span", "No call heard"));
  li.append(
    time,
    calls,
    tag("p", row.text || "Speech unclear"),
    player(row, index, when),
  );
  return li;
}

function release(node: Element) {
  const sound = node.querySelector("audio");
  if (!sound) return;
  sound.pause();
  sound.removeAttribute("src");
  sound.load();
  if (sound === playing) playing = undefined;
}

function show(data: Log) {
  if (data.session !== session) {
    Array.from(log.children).forEach(release);
    log.replaceChildren();
    session = data.session;
  }
  get("source").textContent = data.demo ? "Synthetic recording" : "Recording";
  const n = data.rows.length;
  get("date").textContent = n
    ? calendar.format(new Date(data.rows[0].time))
    : "";
  data.rows.forEach((row, i) => {
    const old = log.children[i];
    if (!old) log.append(render(row, i));
    else if (!row.peaks.length && old.querySelector("audio, button")) {
      release(old);
      old.replaceWith(render(row, i));
    }
  });
  get("status").textContent =
    data.status === "failed"
      ? "Transcription stopped. Check the recording and speech settings."
      : data.status === "processing"
        ? "Transcribing the recording…"
        : n
          ? n + (n === 1 ? " over" : " overs")
          : "No speech detected in this recording.";
  get("connection").textContent = "";
}

async function refresh() {
  try {
    const response = await fetch("/api/log", {
      signal: AbortSignal.timeout(8000),
    });
    if (!response.ok) throw Error();
    show(await response.json());
  } catch {
    get("connection").textContent = "Connection lost. Retrying…";
  } finally {
    setTimeout(refresh, 2000);
  }
}
refresh();
