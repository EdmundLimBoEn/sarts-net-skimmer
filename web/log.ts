import "./log.css";

type Network = {
  flag?: string;
  call: string;
  dmr: string;
  status: "bridge" | "speech" | "confirmed" | "different" | "network";
};
type Over = {
  network: Network | null;
  time: string;
  calls: { call: string; heard: string; confidence: number }[];
  text: string;
  peaks: number[];
  duration: number;
};
type Log = {
  session: string;
  demo: boolean;
  live: { tg: number; dry: boolean; stats: { started?: number } } | null;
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
const reveal = get("show-flagged") as HTMLInputElement;
reveal.onchange = () => {
  log.querySelectorAll<HTMLElement>("[data-flag]").forEach(item => {
    item.hidden = !reveal.checked;
  });
};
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
  const net = row.network;
  const direct = net && net.status !== "speech" && net.status !== "bridge";
  if (direct) calls.append(tag("strong", net.call), tag("small", "Hoseline"));
  else
    for (const hit of row.calls) {
      const score = Math.round(hit.confidence * 100) + "% match";
      calls.append(tag("strong", hit.call), tag("small", net?.status === "bridge" ? "Guess · " + score : score));
      if (hit.heard !== hit.call)
        calls.append(tag("small", "Heard as " + hit.heard));
    }
  if (!direct && !row.calls.length) calls.append(tag("span", "No call heard"));
  const detail = net ? tag("div", "", "attribution") : player(row, index, when);
  if (net) {
    if (net.flag) {
      li.dataset.flag = net.flag;
      li.hidden = !reveal.checked;
      detail.append(tag("strong", net.flag));
    }
    if (net.status === "bridge")
      detail.append(
        tag(
          "span",
          net.call ? "Possible bridge · " + net.call : "Possible bridge",
        ),
      );
    if (net.dmr) detail.append(tag("span", "DMR " + net.dmr));
    const state = {
      confirmed: "Speech agrees",
      different: "Speech suggests " + row.calls.map((h) => h.call).join(", "),
      network: "No spoken call detected",
      bridge: row.calls.length ? "From speech" : "Speaker unknown",
      speech: row.calls.length ? "From speech" : "Speaker unknown",
    };
    detail.append(tag("span", state[net.status]));
  }
  li.append(time, calls, tag("p", row.text || "Speech unclear"), detail);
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
    reveal.checked = false;
  }
  const live = data.live;
  get("source").textContent = live
    ? (live.dry ? "Offline test" : "Hoseline") + " · TG " + live.tg
    : data.demo
      ? "Synthetic recording"
      : "Recording";
  get("detail").textContent = live ? "Source check" : "Audio";
  const n = data.rows.length;
  get("date").textContent = n
    ? calendar.format(new Date(data.rows[0].time))
    : "";
  const flagged = data.rows.filter(row => row.network?.flag).length;
  get("flag-control").hidden = !flagged;
  get("flag-count").textContent = "(" + flagged + ")";
  data.rows.forEach((row, i) => {
    const old = log.children[i];
    const key = JSON.stringify([row.calls, row.network, row.peaks.length]);
    if (old?.getAttribute("data-key") === key) return;
    const item = render(row, i);
    item.dataset.key = key;
    if (old) {
      release(old);
      old.replaceWith(item);
    } else log.append(item);
  });
  get("status").textContent =
    data.status === "failed"
      ? "Transcription stopped. Check the recording and speech settings."
      : data.status === "processing"
        ? "Transcribing the recording…"
        : n
          ? n + (n === 1 ? " over" : " overs")
          : "No speech detected in this recording.";
  if (live)
    get("status").textContent =
      data.status === "failed"
        ? "Listening stopped. Check the player and audio sink."
        : data.status === "complete"
          ? "Listening finished · " + n + (n === 1 ? " over" : " overs")
          : !live.stats.started
            ? "Preparing the player…"
            : live.dry
              ? "Playing synthetic overs…"
              : "Listening on TG " + live.tg + " · Audio is not saved.";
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
