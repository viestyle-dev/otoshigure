"""The otoshigure_core graph must run with portable nodes only (no devices, no
files, no engine), on the embedded runtime's Python version.

Run from this folder:  uv run pytest -q
"""

from __future__ import annotations

import asyncio
import json
import sys

import cv2
import numpy as np
import pytest

from nonoha_core.node import BaseNodeFlow

from host import WORKSPACE, activate, build_graph, portable_registry

FOOTAGE = WORKSPACE / "flows" / "default.vnf" / "graphs" / "app.vng" / "data" / "footage" / "test_sway.mp4"
FRAMES, DEMANDS = 60, 40
CORE_GRAPH = WORKSPACE / "flows" / "default.vnf" / "graphs" / "otoshigure_core.vng" / "graph.json"


def saved_scene() -> str:
    """The scene ScenePreset starts with: the last one chosen, saved with the graph."""
    nodes = json.loads(CORE_GRAPH.read_text(encoding="utf-8"))["nodes"]
    return next(n["properties"]["scene"] for n in nodes.values() if n["type"] == "ScenePreset")


def gray_frames(n: int) -> list[np.ndarray]:
    """Frames from the test clip if present, else synthetic moving texture."""
    frames = []
    cap = cv2.VideoCapture(str(FOOTAGE)) if FOOTAGE.exists() else None
    rng = np.random.default_rng(0)
    base = cv2.GaussianBlur(rng.integers(0, 255, (180, 640), dtype=np.uint8), (0, 0), 4)
    for i in range(n):
        ok, frame = cap.read() if cap is not None else (False, None)
        if ok and frame is not None:
            frame = cv2.cvtColor(cv2.resize(frame, (320, 180), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        else:
            frame = np.ascontiguousarray(np.roll(base, 3 * i, axis=1)[:, :320])
        frames.append(frame)
    if cap is not None:
        cap.release()
    return frames


def run_core(threaded: bool) -> dict[str, list]:
    async def main():
        registry = portable_registry()
        flow = BaseNodeFlow()
        graph = build_graph(flow, registry, "otoshigure_core", {
            "OpticalFlowFarneback": {"threaded": threaded},
            "BlobCounter": {"threaded": threaded},
        })
        got: dict[str, list] = {}
        for name in ("audio", "primed", "energy", "vectors", "beta", "summary", "notes", "scene", "count"):
            got[name] = []
            graph.outputs[name].subscribe(id(got[name]), lambda v, k=name: got[k].append(v[0]))
        activate(graph)  # ScenePreset emits its settings on activation

        graph.inputs["start"].dispatch([np.array([True])])
        frames = gray_frames(FRAMES)
        demands = 0
        for i, frame in enumerate(frames):
            graph.inputs["frame"].dispatch([frame[np.newaxis]])
            if i % 3 == 0 and demands < DEMANDS:  # the player asks for more audio
                graph.inputs["demand"].dispatch([np.array([True])])
                demands += 1
            await asyncio.sleep(0.01 if threaded else 0)
        while demands < DEMANDS:
            graph.inputs["demand"].dispatch([np.array([True])])
            demands += 1
        await asyncio.sleep(0.3 if threaded else 0)
        flow.finalize()
        return got

    return asyncio.run(main())


@pytest.mark.parametrize("threaded", [False, True])
def test_core_graph_makes_music_from_frames(threaded):
    got = run_core(threaded)

    blocks = got["audio"]
    assert len(blocks) >= DEMANDS  # prefill + one per demand
    assert all(b.ndim == 2 and b.shape[1] == 2 for b in blocks)
    audio = np.concatenate(blocks)
    assert np.all(np.isfinite(audio))
    assert np.sqrt(np.mean(audio**2)) > 1e-4  # not silent
    assert np.max(np.abs(audio)) <= 1.0  # soft clip keeps it in range

    assert got["primed"] and bool(got["primed"][0][0])
    assert got["energy"] and got["energy"][-1].shape == (1, 6, 8)
    assert got["vectors"][-1].shape == (1, 6, 8, 2)
    assert got["summary"][-1].shape == (1, 7)
    assert str(got["scene"][0][0]) == saved_scene()


def test_no_device_libraries_loaded():
    run_core(threaded=False)
    assert "sounddevice" not in sys.modules
    assert "nonoha_engine" not in sys.modules


def test_runs_on_embedded_python():
    assert sys.version_info[:2] == (3, 13)
