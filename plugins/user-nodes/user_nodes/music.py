"""Flow-to-music mapping for the Nagare demo.

ScenePreset    scene name (manual or from AI) -> musical settings
FlowToMusic    motion features + fluctuation -> synth controls (+ a summary for AI)
ScaleQuantizer motion-grid onsets -> note events (row = pitch, column = pan)
SceneChangeDetector  decides when the scene changed enough to ask AI again
"""

from __future__ import annotations

import json
import math
import time

import numpy as np

from nonoha_core.data_type import DataType, PortValueType, PropertyDataType
from nonoha_core.node import BaseNode, NodeDoc
from nonoha_core.port import PortValue, StaticTypeInputPort, StaticTypeOutputPort

F32 = PortValueType(DataType.Float32)
F64 = PortValueType(DataType.Float64)
STR = PortValueType(DataType.String)
BOOL = PortValueType(DataType.Bool)
ANY = PortValueType(DataType.Any)
NOTES = PortValueType(DataType.Float32, (-1, 3))


def _in(node, name, vtype, cb):
    port = StaticTypeInputPort(name, [vtype])
    port.subscribe(id(node), cb)
    node.inputs[name] = port
    return port


def _out(node, name, vtype):
    port = StaticTypeOutputPort(name, [vtype])
    node.outputs[name] = port
    return port


def _f32(x: float) -> np.ndarray:
    return np.array([x], dtype=np.float32)


SCALES: dict[str, tuple[int, ...]] = {
    "yo": (0, 2, 5, 7, 9),  # 陽音階
    "minyo": (0, 3, 5, 7, 10),  # 民謡音階
    "hirajoshi": (0, 2, 3, 7, 8),
    "major_pentatonic": (0, 2, 4, 7, 9),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
}

SCENES: dict[str, dict] = {
    "forest": {"root_hz": 196.00, "scale": "yo", "voice": "chime", "noise_color": "pink", "reverb_mix": 0.45, "energy_gain": 1.0},
    "river": {"root_hz": 174.61, "scale": "major_pentatonic", "voice": "pluck", "noise_color": "brown", "reverb_mix": 0.35, "energy_gain": 0.8},
    "crosswalk": {"root_hz": 220.00, "scale": "minyo", "voice": "pluck", "noise_color": "white", "reverb_mix": 0.25, "energy_gain": 1.2},
    "traffic": {"root_hz": 130.81, "scale": "dorian", "voice": "bell", "noise_color": "brown", "reverb_mix": 0.3, "energy_gain": 0.7},
}


# --- ScenePreset ---------------------------------------------------------------------


class ScenePresetNode(BaseNode):
    """Turn a scene name (chosen by hand or by AI) into musical settings."""

    @classmethod
    def describe(cls, properties=None):
        return NodeDoc(
            description=(
                "Scene -> musical settings (root, scale, voice, noise color, "
                "reverb, energy gain). Scenes: " + ", ".join(SCENES) + ". "
                "'ai_json' accepts {\"scene\": ...} from an AI node when follow_ai is on."
            ),
            category="Nagare",
            inputs={"ai_json": "JSON text from an AI node; its 'scene' field selects the scene"},
            outputs={
                "scene": "Current scene name",
                "root_hz": "Root frequency in Hz",
                "scale": "Scale name for ScaleQuantizer",
                "voice": "PolyVoice voice (pluck, bell, chime)",
                "noise_color": "Noise color (white, pink, brown)",
                "reverb_mix": "Reverb wet/dry mix",
                "energy_gain": "Gain applied to motion energy",
            },
        )

    PROPERTIES = {
        "scene": {"description": "Scene: " + ", ".join(SCENES), "data_type": "str", "default_value": "forest"},
        "follow_ai": {"description": "Let 'ai_json' switch the scene", "data_type": "bool", "default_value": True},
    }

    def __init__(self, name: str):
        super().__init__(name, "ScenePreset")
        _in(self, "ai_json", STR, self._on_ai_json)
        self._outs = {
            "scene": _out(self, "scene", STR),
            "root_hz": _out(self, "root_hz", F64),
            "scale": _out(self, "scale", STR),
            "voice": _out(self, "voice", STR),
            "noise_color": _out(self, "noise_color", STR),
            "reverb_mix": _out(self, "reverb_mix", F32),
            "energy_gain": _out(self, "energy_gain", F64),
        }
        self._scene = str(self.properties["scene"])
        self._follow_ai = bool(self.properties["follow_ai"])

    def activate(self):
        self._emit()

    def _emit(self):
        scene = self._scene
        preset = SCENES[scene]
        self._outs["scene"].dispatch([np.array([scene])])
        self._outs["root_hz"].dispatch([np.array([preset["root_hz"]], dtype=np.float64)])
        self._outs["scale"].dispatch([np.array([preset["scale"]])])
        self._outs["voice"].dispatch([np.array([preset["voice"]])])
        self._outs["noise_color"].dispatch([np.array([preset["noise_color"]])])
        self._outs["reverb_mix"].dispatch([_f32(preset["reverb_mix"])])
        self._outs["energy_gain"].dispatch([np.array([preset["energy_gain"]], dtype=np.float64)])

    def _select(self, scene: str) -> bool:
        scene = scene.strip().lower()
        if scene not in SCENES or scene == self._scene:
            return False
        self.properties["scene"] = self._scene = scene
        self._emit()
        return True

    def _on_ai_json(self, values: list[PortValue]):
        if not self._follow_ai:
            return
        try:
            data = json.loads(str(values[0][-1]))
        except (ValueError, TypeError):
            return
        if isinstance(data, dict) and isinstance(data.get("scene"), str):
            if self._select(data["scene"]) and self.parent_graph is not None:
                self.parent_graph.notify_node_updated(self)

    def set_properties(self, properties: dict[str, PropertyDataType]):
        if "follow_ai" in properties:
            self.properties["follow_ai"] = self._follow_ai = bool(properties["follow_ai"])
        if "scene" in properties:
            scene = str(properties["scene"]).strip().lower()
            if scene not in SCENES:
                raise ValueError(f"scene must be one of {sorted(SCENES)}")
            self._select(scene)
        if self.parent_graph is not None:
            self.parent_graph.notify_node_updated(self)


# --- FlowToMusic ---------------------------------------------------------------------

SUMMARY_LABELS = (
    "motion_energy",
    "flow_speed",
    "flow_direction_rad",
    "flow_coherence",
    "moving_objects",
    "fluctuation_beta",
    "energy_0to1",
)


class FlowToMusicNode(BaseNode):
    """Map motion features and fluctuation to synth controls."""

    @classmethod
    def describe(cls, properties=None):
        return NodeDoc(
            description=(
                "Maps motion to sound: energy -> pad level and brightness, "
                "flow speed -> noise level and band, flow direction -> noise "
                "pan, moving objects -> note density. 'lfo' (a 1/f "
                "fluctuation) makes the pad breathe. Evaluated on each "
                "mean_energy value; other inputs are latched."
            ),
            category="Nagare",
            inputs={
                "mean_energy": "Mean motion energy (e.g. MotionGrid.mean_energy)",
                "speed": "Mean flow speed (MotionGrid.speed)",
                "direction": "Mean flow direction in radians (MotionGrid.direction)",
                "coherence": "Flow coherence 0-1 (MotionGrid.coherence)",
                "count": "Number of moving objects (BlobCounter.count)",
                "beta": "Fluctuation exponent (FluctuationAnalyzer.beta)",
                "lfo": "1/f control fluctuation (FluctuationLFO.value)",
            },
            outputs={
                "pad_freq0": "Pad root frequency (Hz)",
                "pad_freq1": "Pad second voice frequency (Hz)",
                "pad_freq2": "Pad third voice frequency (Hz)",
                "pad_amp": "Pad amplitude per voice",
                "pad_cutoff": "Pad filter cutoff (Hz)",
                "noise_amp": "Noise amplitude",
                "noise_cutoff": "Noise band center (Hz)",
                "noise_pan": "Noise pan -1..1 (left-right flow)",
                "density": "Note density 0-1 for ScaleQuantizer",
                "summary": "Feature vector for AI / scene-change detection: " + ", ".join(SUMMARY_LABELS),
            },
        )

    PROPERTIES = {
        "root_hz": {"description": "Pad root in Hz (wire from ScenePreset.root_hz)", "data_type": "f64", "default_value": 196.0},
        "energy_gain": {"description": "Motion energy gain (wire from ScenePreset)", "data_type": "f64", "default_value": 1.0},
        "energy_ref": {"description": "Motion energy that counts as 'busy' (pixels/frame)", "default_value": 2.0},
        "count_ref": {"description": "Object count that gives full note density", "default_value": 8.0},
        "pad_intervals": {"description": "Pad voices in semitones above the root, comma separated", "default_value": "0,7,16"},
        "breath": {"description": "How strongly the lfo moves the pad level (0-1)", "default_value": 0.3},
    }

    def __init__(self, name: str):
        super().__init__(name, "FlowToMusic")
        self._latched = {"speed": 0.0, "direction": 0.0, "coherence": 0.0, "count": -1.0, "beta": float("nan"), "lfo": 0.0}
        _in(self, "mean_energy", F32, self._on_energy)
        for key in ("speed", "direction", "coherence", "beta", "lfo"):
            _in(self, key, F32, lambda v, k=key: self._latch(k, v))
        _in(self, "count", ANY, lambda v: self._latch("count", v))
        names = ("pad_freq0", "pad_freq1", "pad_freq2", "pad_amp", "pad_cutoff",
                 "noise_amp", "noise_cutoff", "noise_pan", "density")
        outs = {n: _out(self, n, F32) for n in names}
        self._out_pad_freqs = (outs["pad_freq0"], outs["pad_freq1"], outs["pad_freq2"])
        self._out_pad_amp = outs["pad_amp"]
        self._out_pad_cutoff = outs["pad_cutoff"]
        self._out_noise_amp = outs["noise_amp"]
        self._out_noise_cutoff = outs["noise_cutoff"]
        self._out_noise_pan = outs["noise_pan"]
        self._out_density = outs["density"]
        self._out_summary = _out(self, "summary", PortValueType(DataType.Float32, (len(SUMMARY_LABELS),)))
        self._mirror()

    def _mirror(self):
        p = self.properties
        self._root_hz = float(p["root_hz"])
        self._gain = float(p["energy_gain"])
        self._inv_ref = 1.0 / max(1e-6, float(p["energy_ref"]))
        self._inv_count_ref = 1.0 / max(1e-6, float(p["count_ref"]))
        self._breath = float(p["breath"])
        try:
            parts = [float(x) for x in str(p["pad_intervals"]).split(",") if x.strip()]
        except ValueError:
            parts = []
        # Frequency ratios of the pad voices, parsed once (not per frame).
        self._pad_ratios = tuple(2.0 ** (semis / 12.0) for semis in (parts + [0.0, 7.0, 16.0])[:3])

    def _latch(self, key: str, values: list[PortValue]):
        self._latched[key] = float(values[0][-1])

    def _on_energy(self, values: list[PortValue]):
        s = self._latched
        speed, direction, coherence, count, lfo = s["speed"], s["direction"], s["coherence"], s["count"], s["lfo"]
        scale = self._gain * self._inv_ref
        energy = float(values[0][-1])
        e = min(1.0, max(0.0, energy * scale))
        v = min(1.0, max(0.0, speed * scale))
        lfo = max(-2.0, min(2.0, lfo))

        root = self._root_hz * (1.0 + 0.003 * lfo)
        for port, ratio in zip(self._out_pad_freqs, self._pad_ratios):
            port.dispatch([_f32(root * ratio)])
        self._out_pad_amp.dispatch([_f32((0.03 + 0.09 * e) * max(0.0, 1.0 + self._breath * lfo))])
        self._out_pad_cutoff.dispatch([_f32((250.0 + 3500.0 * e ** 0.7) * (1.0 + 0.15 * lfo))])
        self._out_noise_amp.dispatch([_f32(0.02 + 0.3 * v)])
        self._out_noise_cutoff.dispatch([_f32(300.0 + 4500.0 * v)])
        pan = math.cos(direction) * min(1.0, max(0.0, coherence))
        self._out_noise_pan.dispatch([_f32(max(-1.0, min(1.0, pan)))])
        density = 1.0 if count < 0 else min(1.0, 0.2 + count * self._inv_count_ref)
        self._out_density.dispatch([_f32(density)])
        beta = s["beta"]
        if not math.isfinite(beta):
            beta = 0.0
        summary = np.array([[energy, speed, direction, coherence, max(0.0, count), beta, e]], dtype=np.float32)
        self._out_summary.dispatch([summary])

    def set_properties(self, properties: dict[str, PropertyDataType]):
        for key in ("root_hz", "energy_gain", "energy_ref", "count_ref", "breath"):
            if key in properties:
                self.properties[key] = float(properties[key])
        if "pad_intervals" in properties:
            self.properties["pad_intervals"] = str(properties["pad_intervals"])
        self._mirror()
        if self.parent_graph is not None:
            self.parent_graph.notify_node_updated(self)


# --- ScaleQuantizer --------------------------------------------------------------------


class ScaleQuantizerNode(BaseNode):
    """Grid onsets -> note events: row picks the pitch, column the pan."""

    @classmethod
    def describe(cls, properties=None):
        return NodeDoc(
            description=(
                "Turns grid onsets into notes on a scale: higher rows play "
                "higher pitches, columns are panned left to right, energy sets "
                "the velocity. At most max_notes per frame; 'density' thins "
                "notes randomly. Scales: " + ", ".join(SCALES) + "."
            ),
            category="Nagare",
            inputs={
                "onsets": "Grid onsets bool[rows x cols] (MotionGrid.onsets)",
                "energy": "Grid energy f32[rows x cols] (MotionGrid.energy)",
                "density": "Probability 0-1 of keeping each note",
            },
            outputs={"notes": "Note events f32[N x 3]: frequency, velocity, pan (for PolyVoice)"},
        )

    PROPERTIES = {
        "scale": {"description": "Scale: " + ", ".join(SCALES), "data_type": "str", "default_value": "yo"},
        "root_hz": {"description": "Lowest note in Hz", "data_type": "f64", "default_value": 196.0},
        "octaves": {"description": "Pitch range in octaves", "default_value": 2},
        "max_notes": {"description": "Maximum notes per frame", "default_value": 3},
        "velocity_ref": {"description": "Cell energy that gives full velocity", "default_value": 3.0},
        "seed": {"description": "Random seed for density (0 = random)", "default_value": 0},
    }

    def __init__(self, name: str):
        super().__init__(name, "ScaleQuantizer")
        _in(self, "onsets", PortValueType(DataType.Bool, (-1, -1)), self._on_onsets)
        _in(self, "energy", PortValueType(DataType.Float32, (-1, -1)), self._on_energy)
        _in(self, "density", F32, self._on_density)
        self._out = _out(self, "notes", NOTES)
        self._energy: np.ndarray | None = None
        self._density = 1.0
        self._rng = np.random.default_rng()
        self._mirror()

    def _mirror(self):
        p = self.properties
        self._steps = SCALES[str(p["scale"])]
        self._octaves = max(1, int(p["octaves"]))
        self._root_hz = float(p["root_hz"])
        self._max_notes = max(1, int(p["max_notes"]))
        self._inv_velocity_ref = 1.0 / max(1e-6, float(p["velocity_ref"]))

    def _on_energy(self, values: list[PortValue]):
        self._energy = values[0][-1].copy()  # kept until the next onsets

    def _on_density(self, values: list[PortValue]):
        self._density = min(1.0, max(0.0, float(values[0][-1])))

    def note_frequency(self, row: int, rows: int) -> float:
        steps = self._steps
        total = len(steps) * self._octaves + 1
        degree = round((rows - 1 - row) / max(1, rows - 1) * (total - 1))
        octave, idx = divmod(degree, len(steps))
        semis = 12 * octave + steps[idx]
        return self._root_hz * 2.0 ** (semis / 12.0)

    def _on_onsets(self, values: list[PortValue]):
        for onsets in values[0]:
            rows, cols = onsets.shape
            cells = np.argwhere(onsets)
            if len(cells) == 0:
                continue
            if self._density < 1.0:
                cells = cells[self._rng.random(len(cells)) < self._density]
            energy = self._energy
            if energy is not None and energy.shape != onsets.shape:
                energy = None
            if energy is not None:
                cells = cells[np.argsort(-energy[cells[:, 0], cells[:, 1]], kind="stable")]
            cells = cells[: self._max_notes]
            if len(cells) == 0:
                continue
            inv_ref = self._inv_velocity_ref
            notes = []
            for r, c in cells:
                velocity = 0.7 if energy is None else min(1.0, max(0.2, float(energy[r, c]) * inv_ref))
                pan = -1.0 + 2.0 * c / max(1, cols - 1)
                notes.append((self.note_frequency(int(r), rows), velocity, pan))
            self._out.dispatch([np.array(notes, dtype=np.float32)[np.newaxis]])

    def set_properties(self, properties: dict[str, PropertyDataType]):
        if "scale" in properties:
            scale = str(properties["scale"])
            if scale not in SCALES:
                raise ValueError(f"scale must be one of {sorted(SCALES)}")
            self.properties["scale"] = scale
        for key, kind in (("root_hz", float), ("octaves", int), ("max_notes", int), ("velocity_ref", float)):
            if key in properties:
                self.properties[key] = kind(properties[key])
        if "seed" in properties:
            seed = int(properties["seed"])
            self.properties["seed"] = seed
            self._rng = np.random.default_rng(seed if seed else None)
        self._mirror()
        if self.parent_graph is not None:
            self.parent_graph.notify_node_updated(self)


# --- SceneChangeDetector --------------------------------------------------------------


class SceneChangeDetectorNode(BaseNode):
    """Fire a trigger when a feature vector changes a lot (rate-limited).

    Compares a fast and a slow moving average of the features. Fires once
    after a warm-up, then whenever the relative difference exceeds the
    threshold, but never more often than the cooldown allows — so expensive
    work (e.g. an AI request) follows events, not a timer.
    """

    @classmethod
    def describe(cls, properties=None):
        return NodeDoc(
            description=(
                "Fires 'trigger' when the features change markedly (fast vs "
                "slow average), at most once per cooldown; once after warm-up; "
                "and on 'force' (e.g. a button) after a short guard."
            ),
            category="Nagare",
            inputs={
                "features": "Feature values (any shape; flattened), e.g. FlowToMusic.summary",
                "force": "Any value: fire now (still at most once per 'force_guard' seconds)",
            },
            outputs={
                "trigger": "True when the scene changed (or was forced)",
                "change": "Current relative change between fast and slow averages",
            },
        )

    PROPERTIES = {
        "threshold": {"description": "Relative change that counts as a new scene", "default_value": 0.35},
        "cooldown": {"description": "Minimum seconds between automatic triggers", "default_value": 30.0},
        "warmup": {"description": "Seconds of features before the first trigger", "default_value": 5.0},
        "force_guard": {"description": "Minimum seconds between forced triggers", "default_value": 2.0},
        "fast": {"description": "Fast average weight per update (0-1)", "default_value": 0.3},
        "slow": {"description": "Slow average weight per update (0-1)", "default_value": 0.02},
    }

    def __init__(self, name: str, clock=time.monotonic):
        super().__init__(name, "SceneChangeDetector")
        _in(self, "features", ANY, self._on_features)
        _in(self, "force", ANY, self._on_force)
        self._out_trigger = _out(self, "trigger", BOOL)
        self._out_change = _out(self, "change", F32)
        self._clock = clock
        self._fast: np.ndarray | None = None
        self._slow: np.ndarray | None = None
        self._started = 0.0  # set with the first features
        self._last_auto = -math.inf
        self._last_force = -math.inf
        self._fired_initial = False
        self._mirror()

    def _mirror(self):
        p = self.properties
        self._k_fast = float(p["fast"])
        self._k_slow = float(p["slow"])
        self._threshold = float(p["threshold"])
        self._cooldown = float(p["cooldown"])
        self._warmup = float(p["warmup"])
        self._force_guard = float(p["force_guard"])

    def _fire(self):
        self._out_trigger.dispatch([np.array([True])])

    def _on_force(self, values: list[PortValue]):
        now = self._clock()
        if now - self._last_force >= self._force_guard:
            self._last_force = now
            self._fire()

    def _on_features(self, values: list[PortValue]):
        x = values[0]
        x = (x[-1] if x.ndim > 1 else x).astype(np.float64).ravel()  # Any-typed input
        now = self._clock()
        fast, slow = self._fast, self._slow
        if fast is None or slow is None or fast.shape != x.shape:
            self._fast, self._slow, self._started = x, x.copy(), now  # x is already a fresh array
            return
        fast += self._k_fast * (x - fast)
        slow += self._k_slow * (x - slow)
        scale = np.abs(slow) + np.abs(fast) + 1e-6
        change = float(np.mean(2.0 * np.abs(fast - slow) / scale))
        self._out_change.dispatch([_f32(change)])

        if now - self._started < self._warmup:
            return
        if not self._fired_initial:
            self._fired_initial = True
            self._last_auto = now
            self._fire()
            return
        if change > self._threshold and now - self._last_auto >= self._cooldown:
            self._last_auto = now
            self._slow = fast.copy()  # the new scene becomes the baseline
            self._fire()

    def set_properties(self, properties: dict[str, PropertyDataType]):
        for key in self.PROPERTIES:
            if key in properties:
                self.properties[key] = float(properties[key])
        self._mirror()
        if self.parent_graph is not None:
            self.parent_graph.notify_node_updated(self)
