"""Tests for the Nagare demo nodes."""

import json

import numpy as np
import pytest

from nonoha_core._testing import assert_all_ports_documented
from nonoha_core.node_registry import NodeRegistry

import user_nodes
from user_nodes.fluctuation import FluctuationAnalyzerNode, FluctuationLFONode, spectral_slope
from user_nodes.motion import MotionOnsetsNode
from user_nodes.music import (
    SCALES,
    SCENES,
    FlowToMusicNode,
    ScaleQuantizerNode,
    SceneChangeDetectorNode,
    ScenePresetNode,
    chord_pitch_classes,
    lead_voices,
)
from user_nodes.video import VideoPacerNode


def collect(port):
    """Every value the port sends (copied: a value is valid during its dispatch only)."""
    got = []
    port.subscribe(id(got), lambda v: got.append(v[0].copy()))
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
    assert len(registry.node_definitions) == 8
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

def feed_energy(node, value, frames):
    for _ in range(frames):
        node.inputs["mean_energy"].dispatch(f32(value))


def test_flow_to_music_follows_the_scenes_own_motion():
    node = FlowToMusicNode("f")
    summary = collect(node.outputs["summary"])
    e = lambda: float(summary[-1][0, 6])  # noqa: E731

    # A canopy (0.1 px/frame) and a waterfall (5 px/frame) both play mid-range once settled
    feed_energy(node, 0.1, 300)
    calm = e()
    other = FlowToMusicNode("g")
    other_summary = collect(other.outputs["summary"])
    feed_energy(other, 5.0, 300)
    assert calm == pytest.approx(float(other_summary[-1][0, 6]), abs=1e-6)
    assert 0.6 < calm < 0.9

    # A surge stands out, then the reference follows it within seconds
    feed_energy(node, 0.3, 1)
    assert e() == 1.0
    feed_energy(node, 0.3, 150)
    assert e() < 0.9

    # Motion below the floor stays quiet
    still = FlowToMusicNode("s")
    still_summary = collect(still.outputs["summary"])
    feed_energy(still, 0.01, 300)
    assert float(still_summary[-1][0, 6]) < 0.15


def test_flow_to_music_follows_a_calmer_clip_within_seconds():
    node = FlowToMusicNode("f")
    summary = collect(node.outputs["summary"])
    feed_energy(node, 3.0, 300)  # a waterfall
    feed_energy(node, 0.2, 150)  # 10 s of a canopy: audible again (it took a minute)
    assert float(summary[-1][0, 6]) > 0.35


def test_flow_to_music_pad_noise_pan_and_density():
    node = FlowToMusicNode("f")
    amp, cutoff, pan = collect(node.outputs["pad_amp"]), collect(node.outputs["pad_cutoff"]), collect(node.outputs["noise_pan"])
    noise = collect(node.outputs["noise_amp"])
    freqs = [collect(node.outputs[f"pad_freq{i}"]) for i in range(3)]
    density, chord = collect(node.outputs["density"]), collect(node.outputs["chord"])

    node.inputs["direction"].dispatch(f32(0.0))  # flow to the right
    node.inputs["coherence"].dispatch(f32(1.0))
    feed_energy(node, 0.2, 200)
    assert density[-1][0] == 1.0  # no object counter wired
    node.inputs["count"].dispatch([np.array([6], dtype=np.int32)])
    feed_energy(node, 0.6, 1)  # a surge: louder, brighter pad and noise

    assert amp[-1][0] > amp[-2][0] and cutoff[-1][0] > cutoff[-2][0] and noise[-1][0] > noise[-2][0]
    assert pan[-1][0] == pytest.approx(1.0)
    assert density[-1][0] == pytest.approx(0.35 + 0.65 * 0.5)
    # The tonic chord of the yo scale (0, 5, 9 semitones), the root in the bass
    assert int(chord[-1][0]) == 0
    assert [float(f[-1][0]) for f in freqs] == pytest.approx([196.0 * 2 ** (s / 12) for s in (0, 5, 9)], rel=1e-4)


def test_flow_to_music_moves_the_harmony_after_the_hold():
    node = FlowToMusicNode("f")
    node.set_properties({"chord_hold": 1.0, "seed": 3})
    chord = collect(node.outputs["chord"])
    freqs = [collect(node.outputs[f"pad_freq{i}"]) for i in range(3)]
    for frame in range(600):  # 40 s at 15 frames/s; the lfo turns every 2 s
        node.inputs["lfo"].dispatch(f32(1.0 if (frame // 30) % 2 else -1.0))
        feed_energy(node, 0.2, 1)
    degrees = [int(c[0]) for c in chord]
    changes = [i for i in range(1, len(degrees)) if degrees[i] != degrees[i - 1]]
    assert len(changes) >= 5
    assert min(np.diff(changes)) >= 15  # never sooner than chord_hold
    # The pad always plays the current chord, with the chord's root in the bass
    steps = SCALES["yo"]
    for i in changes:
        semis = [12 * np.log2(float(f[i][0]) / (196.0 * (1 + 0.003 * float(np.sign((i // 30) % 2 - 0.5))))) for f in freqs]
        classes = sorted(round(s) % 12 for s in semis)
        assert classes == sorted(chord_pitch_classes(steps, degrees[i]))
        assert -5 <= round(semis[0]) <= 6 and round(semis[0]) % 12 == steps[degrees[i]]

    still = FlowToMusicNode("s")
    still.set_properties({"chord_hold": 0.0})
    still_chord = collect(still.outputs["chord"])
    for frame in range(600):
        still.inputs["lfo"].dispatch(f32(1.0 if (frame // 30) % 2 else -1.0))
        feed_energy(still, 0.2, 1)
    assert {int(c[0]) for c in still_chord} == {0}


def test_lead_voices_moves_each_voice_to_the_nearest_tone():
    yo = SCALES["yo"]
    first = lead_voices(None, chord_pitch_classes(yo, 0))
    assert first == (0, 5, 9)
    second = lead_voices(first, chord_pitch_classes(yo, 2))  # the chord on the fourth: 5, 9, 2
    assert second[0] == 5
    assert sorted(v % 12 for v in second[1:]) == [2, 9]
    assert abs(second[1] - first[1]) + abs(second[2] - first[2]) <= 5


# --- MotionOnsets ---------------------------------------------------------------------------

def motion_frame(node, energy, vectors=None):
    """One MotionGrid frame, in its order: energy, then vectors."""
    node.inputs["energy"].dispatch([energy[np.newaxis]])
    if vectors is None:
        vectors = np.zeros((*energy.shape, 2), np.float32)
    node.inputs["vectors"].dispatch([vectors[np.newaxis]])


def test_motion_onsets_are_relative_to_each_cells_own_level():
    def run(scale):
        node = MotionOnsetsNode("m")
        onsets = collect(node.outputs["onsets"])
        grid = np.full((2, 3), scale, np.float32)
        for _ in range(60):
            motion_frame(node, grid)
        burst = grid.copy()
        burst[1, 2] *= 3.0
        for _ in range(5):  # stays high: one onset, not five
            motion_frame(node, burst)
        for _ in range(60):  # settles back, re-arms
            motion_frame(node, grid)
        motion_frame(node, burst)
        assert len(onsets) == 126  # one evaluation per frame
        return [np.argwhere(o[0]).tolist() for o in onsets if o[0].any()]

    assert run(0.5) == [[[1, 2]], [[1, 2]]]
    assert run(5.0) == run(0.5)  # a waterfall and a breeze behave alike
    assert run(0.005) == []  # flicker below the floor never fires


def test_motion_onsets_strength_and_flow_of_the_same_frame():
    node = MotionOnsetsNode("m")
    strength, flow = collect(node.outputs["strength"]), collect(node.outputs["flow"])
    calm = np.full((1, 2), 0.1, np.float32)
    motion_frame(node, calm)
    surge = np.full((1, 2), 2.0, np.float32)
    vectors = np.zeros((1, 2, 2), np.float32)
    vectors[0, 0] = (2.0, 0.0)  # everything in the cell moves right
    vectors[0, 1] = (0.0, -0.4)  # mostly random, a little upward
    motion_frame(node, surge, vectors)

    # The onset frame's own vectors over its own energy (not the calm frame's)
    np.testing.assert_allclose(flow[1][0, 0, 0], (1.0, 0.0), atol=1e-6)
    np.testing.assert_allclose(flow[1][0, 0, 1], (0.0, -0.2), atol=1e-6)
    assert strength[0][0].max() == 0.0
    assert strength[1][0][0, 0] == pytest.approx(0.95, abs=1e-6)  # (2 - 0.1) / 2

    # Vectors first works too: a frame is evaluated once both are in
    other = MotionOnsetsNode("o")
    other_flow = collect(other.outputs["flow"])
    other.inputs["vectors"].dispatch([vectors[np.newaxis]])
    assert other_flow == []
    other.inputs["energy"].dispatch([surge[np.newaxis]])
    np.testing.assert_allclose(other_flow[0][0, 0, 0], (1.0, 0.0), atol=1e-6)


def test_motion_onsets_follow_a_calmer_clip_quickly():
    node = MotionOnsetsNode("m")
    onsets = collect(node.outputs["onsets"])
    busy, calm = np.full((1, 1), 3.0, np.float32), np.full((1, 1), 0.1, np.float32)
    for _ in range(150):
        motion_frame(node, busy)
    for _ in range(120):  # 8 s of the calmer clip
        motion_frame(node, calm)
    onsets.clear()
    motion_frame(node, calm * 3.0)
    assert onsets[-1][0].any()  # its own surges play again


# --- ScaleQuantizer -----------------------------------------------------------------------

def quantizer(**props):
    node = ScaleQuantizerNode("q")
    node.set_properties({"root_hz": 100.0, "scale": "yo", "octaves": 1, "chord_bias": 0.0,
                         "run_threshold": 2.0, "seed": 5, **props})
    return node, collect(node.outputs["notes"]), collect(node.outputs["played"])


def frame(node, cells=(), shape=(3, 4), strength=None, flow=None):
    onsets = np.zeros(shape, bool)
    for r, c in cells:
        onsets[r, c] = True
    if strength is not None:
        node.inputs["strength"].dispatch([strength[np.newaxis]])
    if flow is not None:
        node.inputs["flow"].dispatch([flow[np.newaxis]])
    node.inputs["onsets"].dispatch([onsets[np.newaxis]])


def test_scale_quantizer_pitch_pan_velocity_and_order():
    node, notes, played = quantizer(max_notes=2, max_rate=100.0)
    strength = np.zeros((3, 4), np.float32)
    strength[0, 0], strength[2, 3], strength[1, 1] = 0.9, 0.5, 0.1
    frame(node, [(0, 0), (2, 3), (1, 1)], strength=strength)

    events = notes[0][0]
    assert events.shape == (2, 3)  # the two strongest onsets
    top, bottom = events
    assert top[0] == pytest.approx(200.0) and bottom[0] == pytest.approx(100.0)  # top row an octave up
    assert top[2] == pytest.approx(-1.0) and bottom[2] == pytest.approx(1.0)
    assert top[1] == pytest.approx(0.25 + 0.75 * 0.9) and bottom[1] == pytest.approx(0.25 + 0.75 * 0.5)
    assert np.argwhere(played[0][0]).tolist() == [[0, 0], [2, 3]]


@pytest.mark.parametrize("density, expected", [(1.0, 15), (0.5, 7.5)])
def test_scale_quantizer_limits_the_note_rate(density, expected):
    node, notes, _ = quantizer(max_rate=1.5)
    node.inputs["density"].dispatch(f32(density))
    for _ in range(150):  # 10 s of frames, an onset in every one
        frame(node, [(1, 1)])
    assert expected <= len(notes) <= expected + 2


def test_scale_quantizer_leans_to_the_chord():
    node, notes, _ = quantizer(max_rate=100.0, max_notes=4, chord_bias=1.0, octaves=2)
    node.inputs["chord"].dispatch([np.array([1], dtype=np.int32)])  # degrees 1, 3, 0
    rows = 6
    for _ in range(20):
        frame(node, [(r, 0) for r in range(rows)], shape=(rows, 2))
    steps = [100.0 * 2 ** (s / 12) for s in SCALES["yo"]]
    for events in notes:
        for f, _, _ in events[0]:
            octave_down = f / 2 ** np.floor(np.log2(f / 100.0) + 1e-9)
            degree = int(np.argmin([abs(octave_down - s) for s in steps]))
            assert degree in (1, 3, 0)


def test_scale_quantizer_plays_a_run_along_the_flow():
    node, notes, _ = quantizer(max_rate=100.0, run_threshold=0.6, run_notes=2, run_step=2 / 15)
    flow = np.zeros((3, 4, 2), np.float32)
    flow[1, 1] = (0.9, 0.1)  # coherent motion to the right
    frame(node, [(1, 1)], flow=flow)
    for _ in range(6):
        frame(node)
    assert [len(n[0]) for n in notes] == [1, 1, 1]  # the note, then two run notes, one every 2 frames
    run = np.concatenate([n[0] for n in notes])
    assert np.all(np.diff(run[:, 0]) > 0)  # up
    assert np.all(np.diff(run[:, 1]) < 0)  # softer
    assert np.all(np.diff(run[:, 2]) > 0)  # and to the right, with the motion


def test_scale_quantizer_keeps_runs_apart():
    node, notes, played = quantizer(max_rate=100.0, run_threshold=0.6, run_gap=1.0)
    flow = np.zeros((3, 4, 2), np.float32)
    flow[:, :] = (0.0, -0.9)  # everything moves up
    for _ in range(30):  # 2 s of onsets in every frame
        frame(node, [(1, 1)], flow=flow)
    onset_notes = sum(int(p[0].sum()) for p in played)
    assert onset_notes == 30 and len(notes) == 30
    run_notes = sum(len(n[0]) for n in notes) - onset_notes
    assert run_notes == 2 * 2  # two runs of two notes: one per second, not one per onset


# --- VideoPacer -------------------------------------------------------------------------------

def test_video_pacer_reads_at_the_files_own_rate():
    node = VideoPacerNode("p")
    counts = collect(node.outputs["count"])
    tick = [np.array([0.0], np.float32)]

    def info(fps):
        node.inputs["video_info"].dispatch([np.array([v], dtype=t) for v, t in
                                            ((640, np.int32), (360, np.int32), (fps, np.float32), (100, np.int32))])

    node.inputs["tick"].dispatch(tick)
    assert int(counts[-1][0]) == 1  # before the file's rate is known
    for fps, ticks, frames in ((30.0, 15, 30), (24.0, 15, 24), (10.0, 15, 10)):
        info(fps)
        counts.clear()
        for _ in range(ticks):
            node.inputs["tick"].dispatch(tick)
        assert sum(int(c[0]) for c in counts) == frames
        assert all(int(c[0]) >= 1 for c in counts)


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



def test_video_pacer_follows_rate_changes_and_ignores_unusable_rates():
    node = VideoPacerNode("p")
    counts = collect(node.outputs["count"])
    tick = [np.array([0.0], np.float32)]

    def info(fps):
        node.inputs["video_info"].dispatch([np.array([v], dtype=t) for v, t in
                                            ((640, np.int32), (360, np.int32), (fps, np.float32), (100, np.int32))])

    def frames(ticks):
        counts.clear()
        for _ in range(ticks):
            node.inputs["tick"].dispatch(tick)
        return sum(int(c[0]) for c in counts)

    info(30.0)
    node.set_properties({"rate": 30.0})  # a faster clock: one frame per tick now, not two
    assert frames(30) == 30
    for fps in (1000.0, float("inf"), float("nan"), 0.0):  # reported by some variable-rate files
        info(fps)
        assert frames(10) == 10
