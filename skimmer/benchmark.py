"""Measure wall time and call identification with an independent temporal reference."""

import argparse
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from .audio import Recording
from .calls import roster
from .pipeline import Over, analyze
from .speech import Local, OpenAISpeech
from .synthetic import EXTRA, HZ, SCRIPT, recording


def align(over: Over, intervals: list[tuple[float, float]]) -> int:
    overlap = [
        min(end, over.start + over.duration) - max(start, over.start)
        for start, end in intervals
    ]
    return overlap.index(max(overlap)) if max(overlap) > 0 else -1


def score(
    expected: list[str | None], detected: list[tuple[int, str]]
) -> tuple[int, int, int]:
    remaining = {(i, call) for i, call in enumerate(expected) if call}
    tp = 0
    for prediction in detected:
        if prediction in remaining:
            tp += 1
            remaining.remove(prediction)
    return tp, len(detected) - tp, len(remaining)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "backends", nargs="+", choices=["small.en", "base.en", "openai"]
    )
    args = parser.parse_args()
    known = roster(Path("known-calls.txt"))
    script = SCRIPT + EXTRA
    with TemporaryDirectory() as folder:
        path = Path(folder) / "net.wav"
        data, intervals = recording(script)
        path.write_bytes(data)
        duration = (len(data) - 44) / (2 * HZ)
        del data
        print(f"{len(script)} labeled overs, {duration:.2f}s recording")
        for backend in args.backends:
            start = perf_counter()
            engine = OpenAISpeech() if backend == "openai" else Local(backend)
            loaded = perf_counter()
            results = list(analyze(Recording(path), engine, known))
            elapsed = perf_counter() - loaded
            predictions = []
            aligned = []
            for over in results:
                i = align(over, intervals)
                aligned.append(i)
                calls = [hit.call for hit in over.calls]
                predictions.extend((i, c) for c in calls)
                print(
                    i,
                    script[i].call if i >= 0 else "-",
                    calls,
                    round(over.latency, 2),
                    over.text,
                )
            print(
                backend,
                "boundaries",
                len(set(aligned) - {-1}),
                "of",
                len(intervals),
                "detected",
                len(results),
            )
            for subset, first, last in [
                ("all", 0, len(script)),
                ("additional", len(SCRIPT), len(script)),
            ]:
                selected = [
                    (i, c)
                    for i, c in predictions
                    if first <= i < last or (subset == "all" and i < 0)
                ]
                tp, fp, fn = score(
                    [
                        line.call if first <= i < last else None
                        for i, line in enumerate(script)
                    ],
                    selected,
                )
                print(
                    f"{subset} TP {tp} FP {fp} FN {fn} precision {tp / max(1, tp + fp):.1%} recall {tp / max(1, tp + fn):.1%}"
                )
            speech = sum(o.duration for o in results)
            times = [o.latency for o in results]
            if not times:
                raise SystemExit("No overs detected")
            print(
                f"init {loaded - start:.2f}s pipeline {elapsed:.2f}s / {duration:.2f}s = {elapsed / duration:.3f} RTF"
            )
            print(
                f"STT {sum(times):.2f}s / {speech:.2f}s = {sum(times) / speech:.3f} RTF, median {median(times):.2f}s, max {max(times):.2f}s"
            )
            del results, engine


if __name__ == "__main__":
    main()
