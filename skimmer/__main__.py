import argparse
import subprocess
from datetime import datetime
from io import BytesIO
from ipaddress import IPv4Address
from pathlib import Path

import uvicorn

from .audio import Recording
from .calls import roster
from .pipeline import analyze
from .server import SGT, Session, application
from .speech import Local, OpenAISpeech


def run(args):
    if args.demo:
        from .synthetic import SCRIPT, recording

        source = Recording(BytesIO(recording([SCRIPT[i] for i in (0, 1, 6, 3)])[0]))
    else:
        source = Recording(args.file)
    engine = OpenAISpeech() if args.backend == "openai" else Local(args.backend)
    yield from analyze(source, engine, roster(args.calls), args.gap_ms)


def main():
    parser = argparse.ArgumentParser(
        description="Skim one recording in a receive-only session."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "purge", help="Discard session audio in the running user service."
    )
    serve = commands.add_parser("serve", help="Start a recording session.")
    source = serve.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path)
    source.add_argument(
        "--demo", action="store_true", help="Generate a short synthetic recording."
    )
    serve.add_argument("--calls", type=Path, default=Path("known-calls.txt"))
    serve.add_argument(
        "--backend", choices=["base.en", "small.en", "openai"], default="small.en"
    )
    serve.add_argument(
        "--host", choices=["127.0.0.1", "tailscale"], default="127.0.0.1"
    )
    serve.add_argument("--port", type=int, default=8793)
    serve.add_argument(
        "--start",
        type=datetime.fromisoformat,
        help="Recording start in ISO format, defaulting to session start in Singapore.",
    )
    serve.add_argument("--gap-ms", type=int, default=950)
    serve.add_argument(
        "--retain-seconds",
        type=int,
        help="Remove each clip after this many seconds, or at session end if sooner.",
    )
    args = parser.parse_args()
    if args.command == "purge":
        subprocess.run(
            ["systemctl", "--user", "reload", "sarts-net-skimmer.service"], check=True
        )
        return
    if args.host == "tailscale":
        address = subprocess.check_output(["tailscale", "ip", "-4"], text=True).strip()
        args.host = str(IPv4Address(address))
    if args.gap_ms < 100 or (
        args.retain_seconds is not None and args.retain_seconds < 1
    ):
        parser.error("Use a gap of at least 100 ms and a positive retention period.")
    if args.file and not args.file.is_file():
        parser.error("Choose a local recording file.")
    if args.backend == "openai":
        from .speech import api_key

        api_key()
    start = args.start or datetime.now(SGT)
    if not start.tzinfo:
        start = start.replace(tzinfo=SGT)
    session = Session(start, args.demo, args.retain_seconds)
    uvicorn.run(
        application(session, run(args)),
        host=str(args.host),
        port=args.port,
        access_log=False,
    )


if __name__ == "__main__":
    main()
