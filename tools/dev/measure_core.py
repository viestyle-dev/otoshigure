"""Measure the CPU that otoshigure_core (analysis and music) needs per second of play.

Runs the core graph as an embedded host would (tools/portability/host.py),
feeding 320x180 gray frames at the 15 Hz analysis rate and asking for audio as
the player does, with every node computing inline. Prints the CPU for one
second of video and music: below 100% means one core keeps up (the engine
also spends on reading the clip, sending to the app and the audio device).

usage (from the workspace folder):
    uv run python tools/dev/measure_core.py [clip] [--seconds 30]
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

import cv2
import numpy as np

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE / "tools" / "portability"))

from host import activate, build_graph, portable_registry  # noqa: E402
from nonoha_core.node import BaseNodeFlow  # noqa: E402

RATE = 15.0  # analysis frames per second
DEMANDS_PER_FRAME = 2 / 3  # audio requests per frame (about 10 per second)


def frames(clip: str | None, n: int) -> list[np.ndarray]:
    out: list[np.ndarray] = []
    if clip:
        cap = cv2.VideoCapture(clip)
        while len(out) < n:
            ok, frame = cap.read()
            if not ok:
                if not out:
                    raise SystemExit(f"cannot read {clip}")
                break
            small = cv2.resize(frame, (320, 180), interpolation=cv2.INTER_AREA)
            out.append(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY))
        cap.release()
    else:  # a moving texture
        rng = np.random.default_rng(0)
        base = cv2.GaussianBlur(rng.integers(0, 255, (180, 960), dtype=np.uint8), (0, 0), 4)
        out = [np.ascontiguousarray(np.roll(base, 3 * i, axis=1)[:, :320]) for i in range(min(n, 200))]
    return [out[i % len(out)] for i in range(n)]


async def run(clip: str | None, seconds: float) -> None:
    graph = build_graph(BaseNodeFlow(), portable_registry(), "otoshigure_core",
                        {"OpticalFlowFarneback": {"threaded": False}, "BlobCounter": {"threaded": False}})
    activate(graph)
    graph.inputs["start"].dispatch([np.array([True])])
    feed = frames(clip, int(seconds * RATE))
    warmup = min(30, len(feed) // 4)
    demands = 0
    c0 = w0 = 0.0
    for i, frame in enumerate(feed):
        if i == warmup:
            c0, w0 = time.process_time(), time.perf_counter()
        graph.inputs["frame"].dispatch([frame[np.newaxis]])
        while demands < (i + 1) * DEMANDS_PER_FRAME:
            graph.inputs["demand"].dispatch([np.array([True])])
            demands += 1
    cpu, wall = time.process_time() - c0, time.perf_counter() - w0
    played = (len(feed) - warmup) / RATE
    print(f"otoshigure_core: {played:.0f} s of play took {cpu:.2f} s of CPU ({cpu / played * 100:.0f}% of one core), "
          f"{wall:.2f} s of time")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("clip", nargs="?")
    parser.add_argument("--seconds", type=float, default=30.0)
    args = parser.parse_args()
    asyncio.run(run(args.clip, args.seconds))


if __name__ == "__main__":
    main()
