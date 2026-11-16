"""Generate a synthetic test clip for developing the Nagare demo.

The clip has three kinds of motion, so every analysis node has something
to measure:

- leaves (upper area): clusters that sway with 1/f-like fluctuation
- water (bottom band): texture flowing to the right at a slowly varying speed
- passers-by: bright blobs that cross the frame now and then

Usage (from the workspace folder):
    python tools/make_test_footage.py [output.mp4] [seconds]

Default output: flows/default.vnf/graphs/app.vng/data/footage/test_sway.mp4
"""

from __future__ import annotations

import pathlib
import sys

import cv2
import numpy as np

W, H, FPS = 640, 360, 15
DEFAULT_OUT = pathlib.Path("flows/default.vnf/graphs/app.vng/data/footage/test_sway.mp4")


def pink_walk(n: int, rng: np.random.Generator) -> np.ndarray:
    """A 1/f-ish random signal of length n, roughly unit amplitude."""
    spectrum = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n)
    f[0] = f[1]
    x = np.fft.irfft(spectrum / np.sqrt(f), n)
    return x / (np.std(x) + 1e-9)


def main(out: pathlib.Path, seconds: float) -> None:
    rng = np.random.default_rng(42)
    frames = int(seconds * FPS)
    out.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    if not writer.isOpened():
        raise SystemExit(f"cannot open a video writer for {out}")

    leaves = [
        (rng.uniform(20, W - 20), rng.uniform(20, H * 0.55), rng.uniform(14, 34), rng.uniform(0.2, 0.9), rng.uniform(0, 6.3))
        for _ in range(40)
    ]
    wind = pink_walk(frames, rng)
    flow_speed = 3.0 + 1.5 * pink_walk(frames, rng)
    texture = cv2.GaussianBlur(rng.integers(0, 255, (H // 3, W * 2), dtype=np.uint8), (0, 0), 3)
    walkers = [(start, rng.uniform(0.4, 0.75) * H, rng.choice([-1, 1])) for start in range(20, frames, 60)]

    offset = 0.0
    for i in range(frames):
        t = i / FPS
        frame = np.zeros((H, W, 3), np.uint8)
        frame[:] = (40, 90, 50)  # BGR: forest green
        gust = 1.0 + 0.6 * wind[i]
        for x0, y0, r, f, ph in leaves:
            x = x0 + 12 * gust * np.sin(2 * np.pi * f * t + ph)
            y = y0 + 4 * np.cos(2 * np.pi * f * 0.7 * t + ph)
            cv2.ellipse(frame, (int(x), int(y)), (int(r), int(r * 0.6)), 20 * np.sin(t * f), 0, 360,
                        (60, int(140 + 60 * np.sin(ph)), 70), -1, cv2.LINE_AA)

        offset = (offset + max(0.5, flow_speed[i])) % W
        band = np.roll(texture, -int(offset), axis=1)[:, :W]
        water = np.stack([band * 0.6 + 80, band * 0.4 + 60, band * 0.2 + 30], axis=-1).astype(np.uint8)
        frame[H - water.shape[0]:] = water

        for start, y, direction in walkers:
            k = i - start
            if 0 <= k < 50:
                x = int((k / 50) * (W + 60) - 30) if direction > 0 else int(W + 30 - (k / 50) * (W + 60))
                cv2.rectangle(frame, (x - 8, int(y) - 24), (x + 8, int(y) + 24), (200, 200, 220), -1)

        writer.write(frame)
    writer.release()
    print(f"wrote {out} ({frames} frames, {W}x{H} @ {FPS} fps)")


if __name__ == "__main__":
    target = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    length = float(sys.argv[2]) if len(sys.argv) > 2 else 40.0
    main(target, length)
