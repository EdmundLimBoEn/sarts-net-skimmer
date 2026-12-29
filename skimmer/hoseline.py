"""Public Hoseline player. The only input device is a private sink monitor."""

import asyncio
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, time

import numpy as np
from playwright.async_api import async_playwright

from .live import FRAME, Splitter, sender


@asynccontextmanager
async def child(*command, env, stdout=None):
    process = await asyncio.create_subprocess_exec(*command, env=env, stdout=stdout)
    try:
        yield process
    finally:
        if process.returncode is None:
            process.terminate()
        await process.communicate()


@asynccontextmanager
async def sink():
    with TemporaryDirectory(prefix="skimmer-") as directory:
        socket = Path(directory) / "native"
        env = {
            "PATH": os.environ["PATH"],
            "HOME": directory,
            "PULSE_SERVER": f"unix:{socket}",
            "PULSE_RUNTIME_PATH": directory,
            "PULSE_SINK": "hoseline",
            "LANG": "C.UTF-8",
        }
        async with child(
            "pulseaudio",
            "-n",
            "--daemonize=no",
            "--use-pid-file=no",
            "--exit-idle-time=-1",
            "--log-level=error",
            "-L",
            "module-null-sink sink_name=hoseline rate=48000",
            "-L",
            f"module-native-protocol-unix socket={socket}",
            env=env,
        ) as daemon:
            async with asyncio.timeout(6):
                while not socket.exists():
                    if daemon.returncode is not None:
                        raise RuntimeError("The private audio sink did not start.")
                    await asyncio.sleep(0.05)
            yield env


@asynccontextmanager
async def player(tg, env, dry_run):
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            channel="chromium",
            headless=True,
            env=env,
            ignore_default_args=["--mute-audio"],
            args=["--disable-dev-shm-usage"],
        )
        try:
            page = await browser.new_page(
                permissions=[], accept_downloads=False, locale="en-US"
            )
            if dry_run:
                await page.context.set_offline(True)
                await page.set_content(f"""<div id="topplayer-menu"><p></p><p></p><p></p>
                    <span class="MuiChip-label">{tg}</span><button aria-label="Stop player"></button></div>
                    <audio></audio><button onclick="document.querySelector('audio').play()">Play</button>""")
            else:
                await page.goto(
                    f"https://hose.brandmeister.network/?subscribe={tg}",
                    wait_until="domcontentloaded",
                )
                await page.get_by_role(
                    "button", name=re.compile("^player", re.IGNORECASE)
                ).click(timeout=15000)
                await page.get_by_text("Hoseline Online", exact=True).wait_for(
                    timeout=15000
                )
                await page.locator("#topplayer-menu .MuiChip-label").wait_for(
                    timeout=8000
                )
            yield page
        finally:
            await browser.close()


READ_PLAYER = """tg => {
    const panel = document.querySelector('#topplayer-menu')
    const chips = [...panel.querySelectorAll('.MuiChip-label')].map(e=>e.innerText.trim())
    if (chips.length!==1 || chips[0]!==tg || !panel.querySelector('[aria-label="Stop player"]:enabled'))
        throw Error('Check the selected talkgroup and player state.')
    const block = [...document.querySelectorAll('.MuiCard-root')].find(c=>c.querySelector('p')?.textContent===tg)
    const rows = block ? Array.from(block.querySelectorAll('p'),p=>p.innerText.trim()) : []
    const active = /^(?:[0-9]+:)+[0-9]+$/.test(rows[1])
    return [Array.from(panel.querySelectorAll('p'),p=>p.innerText.trim()),active ? rows[3] : '']
}"""


async def demo_audio(page, tg):
    from base64 import b64encode

    from .synthetic import SCRIPT, recording

    for idx, call, dmr in [(1, "9V1ABC", "5250001"), (3, "9V1RS", "525001")]:
        data, _ = await asyncio.to_thread(recording, [SCRIPT[idx]])
        await page.evaluate(
            """([src,call,tg])=>{
            const rows=document.querySelectorAll('p')
            const audio=document.querySelector('audio')
            audio.src='data:audio/wav;base64,'+src
            audio.onplay=()=>{rows[0].innerText=call;rows[1].innerText=tg}
            audio.onended=()=>rows.forEach(p=>p.innerText='')
        }""",
            [b64encode(data).decode(), f"{call} ({dmr})", str(tg)],
        )
        await page.get_by_text("Play", exact=True).click()
        await page.wait_for_function("document.querySelector('audio').ended")
        await asyncio.sleep(0.8)


async def capture(tg, dry_run, seconds, emit, stats):
    async with (
        sink() as env,
        player(tg, env, dry_run) as page,
        child(
            "parec",
            "--raw",
            "--device=hoseline.monitor",
            "--rate=16000",
            "--format=s16le",
            "--channels=1",
            "--latency-msec=50",
            env=env,
            stdout=asyncio.subprocess.PIPE,
        ) as recorder,
    ):
        split = Splitter()
        start = monotonic()
        stats.update(started=time(), frames=0, audible=0, events=0)
        demo = asyncio.create_task(demo_audio(page, tg)) if dry_run else None
        try:
            while not seconds or monotonic() - start < seconds:
                if demo and demo.done():
                    await demo
                    break
                async with asyncio.timeout(5):
                    pcm = await recorder.stdout.readexactly(2 * FRAME)
                    lines, card = await page.evaluate(READ_PLAYER, str(tg))
                samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
                current = sender(tg, lines, card)
                stats["frames"] += 1
                stats["audible"] += int(np.max(np.abs(samples)) > 0.002)
                stats["events"] += int(current is not None)
                if tx := split.feed(samples, current):
                    emit(tx)
            if tx := split.finish():
                emit(tx)
            stats["elapsed"] = round(monotonic() - start, 2)
        finally:
            if demo:
                demo.cancel()
                await asyncio.gather(demo, return_exceptions=True)


class Hoseline:
    def __init__(self, args):
        self.args = args
        self.stats = {}

    async def __aiter__(self):
        from .calls import roster
        from .live import recognize
        from .speech import Local

        args = self.args
        known = roster(args.calls)
        engine = await asyncio.to_thread(Local, args.backend, offline=True)
        queue = asyncio.Queue(maxsize=8)

        async def produce():
            await capture(
                args.tg, args.dry_run, args.seconds, queue.put_nowait, self.stats
            )
            await queue.put(None)

        async with asyncio.TaskGroup() as group:
            group.create_task(produce())
            while (tx := await queue.get()) is not None:
                rows = await asyncio.to_thread(
                    recognize, tx, engine, known, {"9V1RS", *args.bridge}
                )
                del tx
                for row in rows:
                    yield row
