"""Measure VideoFileCapture's readers on a clip: CPU and time per frame.

For checking a machine (a Mac, a Raspberry Pi): which readers work, whether
they decode in hardware, and what a frame costs.

usage (from the workspace folder):
    uv run python tools/dev/measure_reader.py <clip> [--size 640x360] [--frames 150]
        [--backends media_foundation,avfoundation,ffmpeg_command,opencv_ffmpeg]

CPU counts this process's threads and, on Linux and macOS, the ffmpeg
processes it ran (Windows does not report a child's time here).
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE / "plugins" / "cv-nodes"))

from cv_nodes import _video_sources  # noqa: E402


def cpu_seconds() -> float:
    t = os.times()
    return t.user + t.system + t.children_user + t.children_system


def measure(path: str, backend: str, output: tuple[int, int, str], frames: int) -> str:
    opener = _video_sources._OPENERS[backend]
    t0 = time.perf_counter()
    source = opener(path, output)
    if source is None:
        return f"{backend:16s} cannot read this clip here"
    opened = time.perf_counter() - t0
    reader = getattr(source, "_reader", None)
    detail = ""
    if reader is not None:
        detail = "hardware decoding" if getattr(reader, "gpu", False) else "CPU decoding"
        decoders = getattr(reader, "_decoders", None)
        if decoders is not None:
            detail += f" ({' '.join(decoders[reader._decoder]) or 'software'})"
    source.read(True, output)  # the first frame was read when opening
    c0, w0 = cpu_seconds(), time.perf_counter()
    n = 0
    for _ in range(frames):
        frame, _ = source.read(True, output)
        if frame is None:
            break
        n += 1
    wall, cpu_before_close = time.perf_counter() - w0, cpu_seconds()
    source.release()  # ffmpeg's time is counted once it has ended
    cpu = max(cpu_before_close, cpu_seconds()) - c0
    shape = "x".join(map(str, frame.shape[1::-1])) if n and frame is not None else "-"
    if backend == "ffmpeg_command" and sys.platform == "win32":
        detail += "; ffmpeg's own CPU is not counted on Windows"
    return (
        f"{backend:16s} {n} frames of {shape}: CPU {cpu / max(n, 1) * 1000:6.1f} ms/frame, "
        f"{n / wall:6.1f} frames/s at most; opened in {opened * 1000:.0f} ms; {detail}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("clip")
    parser.add_argument("--size", default="640x360")
    parser.add_argument("--fit", default="cover")
    parser.add_argument("--frames", type=int, default=150)
    parser.add_argument("--backends", default=",".join(b for b in _video_sources.BACKENDS if b != "auto"))
    args = parser.parse_args()
    width, height = (int(v) for v in args.size.lower().split("x"))
    print(f"{args.clip} on {sys.platform}, output {width}x{height} {args.fit}")
    for backend in args.backends.split(","):
        print(measure(args.clip, backend.strip(), (width, height, args.fit), args.frames), flush=True)


if __name__ == "__main__":
    main()
