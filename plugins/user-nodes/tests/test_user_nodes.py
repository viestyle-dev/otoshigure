"""Tests for the Nagare demo nodes."""

import json

import numpy as np
import pytest

from nonoha_core._testing import assert_all_ports_documented
from nonoha_core.node_registry import NodeRegistry

import user_nodes
from user_nodes.fluctuation import FluctuationAnalyzerNode, FluctuationLFONode, spectral_slope
from user_nodes.music import (
    SCENES,
    FlowToMusicNode,
    ScaleQuantizerNode,
    SceneChangeDetectorNode,
    ScenePresetNode,
)


def collect(port):
    got = []
    port.subscribe(id(got), lambda v: got.append(v[0]))
    return got


def f32(x):
    return [np.array([x], dtype=np.float32)]


def power_law_noise(beta, n=4096, seed=0):
    rng = np.random.default_rng(seed)
    spectrum = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n)
    f[0] = f[1]
    return np.fft.irfft(spectrum * f ** (-beta / 2.0), n)


def test_registration_and_documentation():
    registry = NodeRegistry()
    user_nodes.register_nodes(registry)
    assert len(registry.node_definitions) == 6
    assert_all_ports_documented(registry)


# --- fluctuation -------------------------------------------------------------------

@pytest.mark.parametrize("beta", [0.0, 1.0, 2.0])
def test_spectral_slope_recovers_beta(beta):
    x = power_law_noise(beta, 8192, seed=int(beta * 10))
    est, _, _, _ = spectral_slope(x, rate=15.0, f_lo=0.05, f_hi=3.0)
    assert est == pytest.approx(beta, abs=0.2)


def test_analyzer_reports_after_window_fills():
    node = FluctuationAnalyzerNode("a")
    node.set_properties({"window": 512, "hop": 64, "min_fill": 0.9})
    beta, fill, psd = collect(node.outputs["beta"]), collect(node.outputs["fill"]), collect(node.outputs["psd"])
    x = power_law_noise(1.0, 2048, seed=3).astype(np.float32)
    for chunk in np.split(x, 64):
        node.inputs["signal"].dispatch([chunk])
    assert fill[0][0] < 0.9 and fill[-1][0] == 1.0
    assert beta and abs(float(beta[-1][0]) - 1.0) < 0.4
    assert psd[-1].ndim == 2 and psd[-1].shape[0] == 1


@pytest.mark.parametrize("beta", [0.5, 1.0, 1.5])
def test_lfo_produces_requested_fluctuation(beta):
    lfo = FluctuationLFONode("l")
    lfo.set_properties({"beta": beta, "seed": 11, "sample_rate": 1000})
    out = collect(lfo.outputs["value"])
    block = [np.zeros(50)]  # 50 samples at 1 kHz = 20 Hz control rate
    for _ in range(16384):
        lfo.inputs["time"].dispatch(block)
    y = np.array([v[0] for v in out])
    est, _, _, _ = spectral_slope(y, rate=20.0, f_lo=0.03, f_hi=1.0)
    assert est == pytest.approx(beta, abs=0.35)
    assert 0.3 < y.std() < 3.0  # roughly unit amplitude


def test_lfo_beta_input_ignores_nan_and_clips():
    lfo = FluctuationLFONode("l")
    lfo.inputs["beta"].dispatch(f32(1.7))
    lfo.inputs["beta"].dispatch(f32(float("nan")))
    assert lfo._beta == pytest.approx(1.7)
    lfo.inputs["beta"].dispatch(f32(3.0))
    assert lfo._beta == pytest.approx(1.8)


# --- ScenePreset ------------------------------------------------------------------------

def test_scene_preset_emits_and_follows_ai():
    node = ScenePresetNode("s")
    scene, root = collect(node.outputs["scene"]), collect(node.outputs["root_hz"])
    node._do_activate()
    assert str(scene[-1][0]) == "forest" and root[-1][0] == SCENES["forest"]["root_hz"]

    node.inputs["ai_json"].dispatch([np.array([json.dumps({"scene": "River", "mood": "calm"})])])
    assert str(scene[-1][0]) == "river"
    node.inputs["ai_json"].dispatch([np.array(["not json"])])
    node.inputs["ai_json"].dispatch([np.array([json.dumps({"scene": "space"})])])
    assert str(scene[-1][0]) == "river" and len(scene) == 2

    node.set_properties({"follow_ai": False})
    node.inputs["ai_json"].dispatch([np.array([json.dumps({"scene": "traffic"})])])
    assert str(scene[-1][0]) == "river"
    with pytest.raises(ValueError):
        node.set_properties({"scene": "moon"})


# --- FlowToMusic ----------------------------------------------------------------------------

def test_flow_to_music_mapping():
    node = FlowToMusicNode("f")
    amp, cutoff, pan = collect(node.outputs["pad_amp"]), collect(node.outputs["pad_cutoff"]), collect(node.outputs["noise_pan"])
    freqs = [collect(node.outputs[f"pad_freq{i}"]) for i in range(3)]
    summary, density = collect(node.outputs["summary"]), collect(node.outputs["density"])

    node.inputs["mean_energy"].dispatch(f32(0.0))
    node.inputs["direction"].dispatch(f32(0.0))  # flow to the right
    node.inputs["coherence"].dispatch(f32(1.0))
    node.inputs["count"].dispatch([np.array([4], dtype=np.int32)])
    node.inputs["mean_energy"].dispatch(f32(2.0))

    assert amp[1][0] > amp[0][0] and cutoff[1][0] > cutoff[0][0]
    assert pan[-1][0] == pytest.approx(1.0)
    assert freqs[0][-1][0] == pytest.approx(196.0)
    assert freqs[1][-1][0] == pytest.approx(196.0 * 2 ** (7 / 12), rel=1e-4)
    assert density[0][0] == 1.0 and density[-1][0] == pytest.approx(0.7)
    assert summary[-1].shape == (1, 7)


# --- ScaleQuantizer -----------------------------------------------------------------------

def test_scale_quantizer_pitch_pan_and_limits():
    node = ScaleQuantizerNode("q")
    node.set_properties({"max_notes": 2, "root_hz": 100.0, "scale": "yo", "octaves": 1})
    notes = collect(node.outputs["notes"])
    onsets = np.zeros((3, 4), bool)
    onsets[0, 0] = onsets[2, 3] = onsets[1, 1] = True
    energy = np.zeros((3, 4), np.float32)
    energy[0, 0], energy[2, 3], energy[1, 1] = 3.0, 1.5, 0.1
    node.inputs["energy"].dispatch([energy[np.newaxis]])
    node.inputs["onsets"].dispatch([onsets[np.newaxis]])

    events = notes[0][0]
    assert events.shape == (2, 3)  # limited to the two most energetic cells
    top, bottom = events[0], events[1]
    assert top[0] == pytest.approx(200.0)  # top row -> one octave up
    assert bottom[0] == pytest.approx(100.0)  # bottom row -> root
    assert top[2] == pytest.approx(-1.0) and bottom[2] == pytest.approx(1.0)
    assert top[1] == pytest.approx(1.0) and bottom[1] == pytest.approx(0.5)

    node.inputs["density"].dispatch(f32(0.0))
    node.inputs["onsets"].dispatch([onsets[np.newaxis]])
    assert len(notes) == 1  # density 0 keeps nothing


# --- SceneChangeDetector ---------------------------------------------------------------------

def test_scene_change_detector_warmup_cooldown_and_force():
    now = [0.0]
    node = SceneChangeDetectorNode("d", clock=lambda: now[0])
    node.set_properties({"warmup": 2.0, "cooldown": 10.0, "threshold": 0.3, "force_guard": 1.0})
    fired = collect(node.outputs["trigger"])

    def feed(value, seconds):
        for _ in range(int(seconds * 10)):
            now[0] += 0.1
            node.inputs["features"].dispatch([np.full((1, 3), value, np.float32)])

    feed(1.0, 1.0)
    assert fired == []
    feed(1.0, 2.0)
    assert len(fired) == 1  # initial interpretation after warm-up
    feed(5.0, 3.0)
    assert len(fired) == 1  # changed, but still in cooldown
    feed(1.0, 10.0)
    assert len(fired) == 2  # change seen once the cooldown passed

    node.inputs["force"].dispatch([np.array([True])])
    node.inputs["force"].dispatch([np.array([True])])
    assert len(fired) == 3  # second press inside the guard is ignored
