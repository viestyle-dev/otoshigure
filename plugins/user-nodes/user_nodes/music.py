"""Flow-to-music mapping for otoshigure.

ScenePreset    scene name (manual or from AI) -> musical settings
FlowToMusic    motion features + fluctuation -> synth controls, the current chord (+ a summary for AI)
ScaleQuantizer motion onsets -> note events (row = pitch, column = pan), runs along the flow
SceneChangeDetector  decides when the scene changed enough to ask AI again

Motion is measured in pixels per frame, which differs by orders of magnitude
between footage (a canopy in the wind, a waterfall, a crowd). The mapping
therefore follows each scene's own motion: FlowToMusic scales energy by a
slowly adapting reference, and the onsets come from each cell's rise above its
own recent level (MotionOnsets).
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
    "forest": {"root_hz": 196.00, "scale": "yo", "voice": "chime", "noise_color": "pink", "noise_gain": 1.0,
               "reverb_mix": 0.45, "energy_gain": 0.85},
    "river": {"root_hz": 174.61, "scale": "major_pentatonic", "voice": "pluck", "noise_color": "pink", "noise_gain": 1.3,
              "reverb_mix": 0.35, "energy_gain": 0.9},
    "crosswalk": {"root_hz": 220.00, "scale": "minyo", "voice": "pluck", "noise_color": "white", "noise_gain": 0.6,
                  "reverb_mix": 0.25, "energy_gain": 0.95},
    "traffic": {"root_hz": 130.81, "scale": "dorian", "voice": "bell", "noise_color": "brown", "noise_gain": 3.0,
                "reverb_mix": 0.3, "energy_gain": 0.9},
}


def chord_pitch_classes(steps: tuple[int, ...], degree: int) -> tuple[int, int, int]:
    """Semitones above the root (0-11) of the chord on a scale degree: every other scale tone.

    Seven-tone scales give triads; pentatonic ones give open, fourth-based chords.
    """
    n = len(steps)
    return tuple(steps[(degree + 2 * k) % n] for k in range(3))  # type: ignore[return-value]


# --- ScenePreset ---------------------------------------------------------------------


class ScenePresetNode(BaseNode):
    """Turn a scene name (chosen by hand or by AI) into musical settings."""

    @classmethod
    def describe(cls, properties=None):
        return NodeDoc(
            description=(
                "Scene -> musical settings (root, scale, voice, noise color and "
                "level, reverb, energy gain). Scenes: " + ", ".join(SCENES) + ". "
                "'ai_json' accepts {\"scene\": ...} from an AI node when follow_ai is on."
            ),
            category="Otoshigure",
            inputs={"ai_json": "JSON text from an AI node; its 'scene' field selects the scene"},
            outputs={
                "scene": "Current scene name",
                "root_hz": "Root frequency in Hz",
                "scale": "Scale name for ScaleQuantizer",
                "voice": "PolyVoice voice (pluck, bell, chime)",
                "noise_color": "Noise color (white, pink, brown)",
                "noise_gain": "Noise level for this color (louder for brown, which a band-pass thins out)",
                "reverb_mix": "Reverb wet/dry mix",
                "energy_gain": "How lively the scene plays its motion (FlowToMusic)",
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
            "noise_gain": _out(self, "noise_gain", F64),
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
        self._outs["noise_gain"].dispatch([np.array([preset["noise_gain"]], dtype=np.float64)])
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

# How readily the harmony moves to a chord whose root is this many semitones above the tonic.
_CHORD_WEIGHTS = {0: 3.0, 5: 3.0, 7: 3.0, 2: 2.0, 3: 2.0, 9: 2.0, 10: 2.0}
_BASS_RANGE = (-5, 6)  # semitones around the tonic: one octave, so the bass is the chord's root
_UPPER_RANGE = (2, 26)


def _nearest_pitch(pitch_class: int, target: float, low: int, high: int) -> int:
    """The pitch (semitones above the tonic) of this class within [low, high] closest to target."""
    candidates = [pitch_class + 12 * octave for octave in range(-2, 4)]
    return min((p for p in candidates if low <= p <= high), key=lambda p: abs(p - target))


def lead_voices(previous: tuple[int, int, int] | None, pitch_classes: tuple[int, int, int]) -> tuple[int, int, int]:
    """Place a chord on the pad's three voices: the root in the bass, the other tones above.

    Each upper voice takes the tone nearest to where it was (smooth voice leading);
    the first chord is stacked upward from the bass.
    """
    root, a, b = pitch_classes
    bass = _nearest_pitch(root, 0, *_BASS_RANGE)
    if previous is None:
        first = min(p for p in (a + 12 * o for o in range(-1, 4)) if p > bass)
        second = min(p for p in (b + 12 * o for o in range(-1, 4)) if p > first)
        return bass, first, second
    best = None
    for x, y in ((a, b), (b, a)):
        upper = (_nearest_pitch(x, previous[1], *_UPPER_RANGE), _nearest_pitch(y, previous[2], *_UPPER_RANGE))
        cost = abs(upper[0] - previous[1]) + abs(upper[1] - previous[2])
        if best is None or cost < best[0]:
            best = (cost, upper)
    return bass, best[1][0], best[1][1]


class FlowToMusicNode(BaseNode):
    """Map motion features and fluctuation to synth controls, and move the harmony."""

    @classmethod
    def describe(cls, properties=None):
        return NodeDoc(
            description=(
                "Maps motion to sound. Motion energy is scaled by a reference that follows "
                "the scene's own motion (it rises within seconds and settles over "
                "adapt_seconds, but falls as fast as it rises once the motion's 1.5 s "
                "average stays under half of it, as with a calmer clip; never below "
                "energy_floor), so a canopy and a waterfall both "
                "use the whole range: energy -> pad level and brightness, noise level and "
                "band; flow direction x coherence -> noise pan; moving objects -> note "
                "density. The pad plays the chord on a degree of the scale (every other "
                "scale tone) and moves to another chord now and then: after chord_hold "
                "seconds, when the 1/f lfo turns or the motion surges. Each voice takes the "
                "nearest tone of the next chord. Evaluated on each mean_energy value (one "
                "per frame); other inputs are latched."
            ),
            category="Otoshigure",
            inputs={
                "mean_energy": "Mean motion energy (e.g. MotionGrid.mean_energy)",
                "speed": "Mean flow speed (MotionGrid.speed), for the summary",
                "direction": "Mean flow direction in radians (MotionGrid.direction)",
                "coherence": "Flow coherence 0-1 (MotionGrid.coherence)",
                "count": "Number of moving objects (BlobCounter.count)",
                "beta": "Fluctuation exponent (FluctuationAnalyzer.beta), for the summary",
                "lfo": "1/f control fluctuation (FluctuationLFO.value)",
            },
            outputs={
                "pad_freq0": "Pad bass: the current chord's root (Hz)",
                "pad_freq1": "Pad upper voice (Hz)",
                "pad_freq2": "Pad upper voice (Hz)",
                "pad_amp": "Pad amplitude per voice",
                "pad_cutoff": "Pad filter cutoff (Hz)",
                "noise_amp": "Noise amplitude",
                "noise_cutoff": "Noise band center (Hz)",
                "noise_pan": "Noise pan -1..1 (left-right flow)",
                "density": "Note density 0-1 for ScaleQuantizer (from the object count)",
                "chord": "Scale degree of the current chord's root (for ScaleQuantizer)",
                "summary": "Feature vector for AI / scene-change detection: " + ", ".join(SUMMARY_LABELS),
            },
        )

    PROPERTIES = {
        "root_hz": {"description": "Tonic in Hz (wire from ScenePreset.root_hz)", "data_type": "f64", "default_value": 196.0},
        "scale": {"description": "Scale of the chords (wire from ScenePreset.scale): " + ", ".join(SCALES),
                  "data_type": "str", "default_value": "yo"},
        "energy_gain": {"description": "How lively the motion plays (wire from ScenePreset)", "data_type": "f64", "default_value": 1.0},
        "noise_gain": {"description": "Noise level (wire from ScenePreset)", "data_type": "f64", "default_value": 1.0},
        "energy_floor": {"description": "Smallest motion reference in pixels per frame: motion below it stays quiet",
                         "data_type": "f64",
                         "default_value": 0.08},
        "adapt_seconds": {"description": "Seconds for the motion reference to settle when the motion calms down "
                          "(it rises 8 times faster)", "data_type": "f64", "default_value": 12.0},
        "count_ref": {"description": "Object count that gives full note density", "data_type": "f64", "default_value": 12.0},
        "breath": {"description": "How strongly the lfo moves the pad level (0-1)", "data_type": "f64", "default_value": 0.3},
        "chord_hold": {"description": "Shortest time on a chord in seconds (0 = the harmony stays)", "data_type": "f64", "default_value": 8.0},
        "rate": {"description": "mean_energy values per second (the frame rate)", "data_type": "f64", "default_value": 15.0},
        "seed": {"description": "Random seed for the chord choices (0 = different every run)", "data_type": "i32", "default_value": 0},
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
        self._out_chord = _out(self, "chord", PortValueType(DataType.Int32))
        self._out_summary = _out(self, "summary", PortValueType(DataType.Float32, (len(SUMMARY_LABELS),)))
        # Output values, rewritten per frame (valid during the dispatch: receivers copy what they keep).
        self._value_of = {outs[n]: np.zeros(1, dtype=np.float32) for n in names}
        self._chord_value = np.zeros(1, dtype=np.int32)
        self._summary_value = np.zeros((1, len(SUMMARY_LABELS)), dtype=np.float32)
        self._voice_ratios: tuple[float, ...] = ()
        self._ref: float | None = None  # motion reference (pixels per frame)
        self._mean = 0.0  # the motion's short average
        self._e_slow = 0.0
        self._degree = 0
        self._voices: tuple[int, int, int] | None = None
        self._frames_on_chord = 0
        self._lfo_sign = 0
        self._steps: tuple[int, ...] = ()
        self._rng = np.random.default_rng(int(self.properties["seed"]) or None)
        self._mirror()

    def _mirror(self):
        p = self.properties
        self._root_hz = float(p["root_hz"])
        self._gain = float(p["energy_gain"])
        self._noise_gain = float(p["noise_gain"])
        self._floor = max(1e-6, float(p["energy_floor"]))
        rate = max(1e-3, float(p["rate"]))
        adapt = max(0.1, float(p["adapt_seconds"]))
        self._k_down = 1.0 - math.exp(-1.0 / (rate * adapt))
        self._k_up = 1.0 - math.exp(-8.0 / (rate * adapt))  # also the fall into a calmer scene
        self._k_mean = 1.0 - math.exp(-1.0 / (rate * 1.5))  # the motion's 1.5 s average
        self._inv_count_ref = 1.0 / max(1e-6, float(p["count_ref"]))
        self._breath = float(p["breath"])
        hold = float(p["chord_hold"])
        self._hold_frames = round(hold * rate) if hold > 0 else 0
        steps = SCALES[str(p["scale"])]
        if steps != self._steps:  # a new scale (scene): start on its tonic, gliding from where the voices are
            self._steps = steps
            self._degree = 0
            self._frames_on_chord = 0
            self._set_voices(lead_voices(self._voices, chord_pitch_classes(steps, 0)))

    def _set_voices(self, voices: tuple[int, int, int]):
        self._voices = voices
        self._voice_ratios = tuple(2.0 ** (semis / 12.0) for semis in voices)

    def _send(self, port: StaticTypeOutputPort, value: float):
        buffer = self._value_of[port]
        buffer[0] = value
        port.dispatch([buffer])

    def _latch(self, key: str, values: list[PortValue]):
        self._latched[key] = float(values[0][-1])

    def _scaled_energy(self, energy: float) -> float:
        """Motion relative to the scene's own: typical motion about 0.5, surges up to 1."""
        x = energy if energy > 0.0 else 0.0  # max(0.0, energy)
        if self._ref is None:
            self._ref = self._mean = x
        self._mean += self._k_mean * (x - self._mean)
        ref = self._ref
        # Up fast; down slowly through ordinary lulls, but fast once the average stays
        # under half the reference: a calmer scene (another clip, the camera turned).
        k = self._k_up if x > ref or 2.0 * self._mean < ref else self._k_down
        ref = self._ref = ref + k * (x - ref)
        floor = self._floor
        scaled = self._gain * x / (1.25 * (ref if ref > floor else floor))  # max(floor, ref)
        return scaled if scaled < 1.0 else 1.0  # min(1.0, scaled)

    def _next_degree(self) -> int:
        steps, current = self._steps, self._degree
        degrees = [d for d in range(len(steps)) if d != current]
        weights = np.array([_CHORD_WEIGHTS.get(steps[d], 1.0) * (1.5 if d == 0 else 1.0) for d in degrees])
        return int(self._rng.choice(degrees, p=weights / weights.sum()))

    def _move_harmony(self, e: float, lfo: float):
        """Change the chord when it has been held long enough and the music gives a reason."""
        self._frames_on_chord += 1
        sign = 1 if lfo > 0.3 else -1 if lfo < -0.3 else 0
        turned = sign != 0 and self._lfo_sign != 0 and sign != self._lfo_sign
        if sign:
            self._lfo_sign = sign
        surge = e - self._e_slow > 0.3
        self._e_slow += 0.02 * (e - self._e_slow)
        hold = self._hold_frames
        if hold <= 0 or self._frames_on_chord < hold:
            return
        if turned or surge or self._frames_on_chord >= 3 * hold:
            self._degree = self._next_degree()
            self._frames_on_chord = 0
            self._set_voices(lead_voices(self._voices, chord_pitch_classes(self._steps, self._degree)))

    def _on_energy(self, values: list[PortValue]):
        # Clamps are conditionals in min/max argument order (a NaN gives the same result).
        s = self._latched
        coherence, count, lfo = s["coherence"], s["count"], s["lfo"]
        lfo = lfo if lfo < 2.0 else 2.0
        lfo = lfo if lfo > -2.0 else -2.0  # max(-2.0, min(2.0, lfo))
        energy = float(values[0][-1])
        e = self._scaled_energy(energy)
        self._move_harmony(e, lfo)

        send = self._send
        detune = self._root_hz * (1.0 + 0.003 * lfo)
        for port, ratio in zip(self._out_pad_freqs, self._voice_ratios):
            send(port, detune * ratio)
        breath = 1.0 + self._breath * lfo
        send(self._out_pad_amp, (0.03 + 0.09 * e) * (breath if breath > 0.0 else 0.0))
        send(self._out_pad_cutoff, (250.0 + 3500.0 * e**0.7) * (1.0 + 0.15 * lfo))
        send(self._out_noise_amp, self._noise_gain * (0.03 + 0.3 * e))
        send(self._out_noise_cutoff, 300.0 + 3000.0 * e**0.8)
        weight = coherence if coherence > 0.0 else 0.0
        pan = math.cos(s["direction"]) * (weight if weight < 1.0 else 1.0)
        pan = pan if pan < 1.0 else 1.0
        send(self._out_noise_pan, pan if pan > -1.0 else -1.0)
        if count < 0:
            density = 1.0
        else:
            share = count * self._inv_count_ref
            density = 0.35 + 0.65 * (share if share < 1.0 else 1.0)
        send(self._out_density, density)
        self._chord_value[0] = self._degree
        self._out_chord.dispatch([self._chord_value])
        beta = s["beta"]
        if not math.isfinite(beta):
            beta = 0.0
        self._summary_value[0] = (energy, s["speed"], s["direction"], coherence, count if count > 0.0 else 0.0, beta, e)
        self._out_summary.dispatch([self._summary_value])

    def set_properties(self, properties: dict[str, PropertyDataType]):
        if "scale" in properties:
            scale = str(properties["scale"])
            if scale not in SCALES:
                raise ValueError(f"scale must be one of {sorted(SCALES)}")
            self.properties["scale"] = scale
        for key in ("root_hz", "energy_gain", "noise_gain", "energy_floor", "adapt_seconds", "count_ref",
                    "breath", "chord_hold", "rate"):
            if key in properties:
                self.properties[key] = float(properties[key])
        if "seed" in properties:
            seed = int(properties["seed"])
            self.properties["seed"] = seed
            self._rng = np.random.default_rng(seed or None)
        self._mirror()
        if self.parent_graph is not None:
            self.parent_graph.notify_node_updated(self)


# --- ScaleQuantizer --------------------------------------------------------------------


class ScaleQuantizerNode(BaseNode):
    """Motion onsets -> note events: row picks the pitch, column the pan; runs follow the flow."""

    @classmethod
    def describe(cls, properties=None):
        return NodeDoc(
            description=(
                "Turns onsets into notes on a scale: higher rows play higher pitches, "
                "columns are panned left to right, the onset strength sets the velocity. "
                "Notes lean to the tones of the current chord (chord_bias). At most "
                "max_rate x density notes per second, strongest onsets first, and max_notes "
                "per frame. A cell whose motion has a clear direction (flow length at least "
                "run_threshold) adds a short run through the chord tones, up for motion to "
                "the right or upward and down otherwise, panned along the motion; runs are "
                "accents, at most one per run_gap seconds. Evaluated "
                "on each onsets value; the other inputs are latched. Scales: "
                + ", ".join(SCALES) + "."
            ),
            category="Otoshigure",
            inputs={
                "onsets": "Cells that just rose, bool[rows x cols] (MotionOnsets.onsets)",
                "strength": "Onset strength 0-1 per cell (MotionOnsets.strength)",
                "flow": "Per-cell flow direction, length = coherence (MotionOnsets.flow)",
                "density": "0-1: scales the note rate (FlowToMusic.density)",
                "chord": "Scale degree of the current chord's root (FlowToMusic.chord)",
            },
            outputs={
                "notes": "Note events f32[N x 3]: frequency, velocity, pan (for PolyVoice)",
                "played": "Cells that started a note this frame, bool[rows x cols]",
            },
        )

    PROPERTIES = {
        "scale": {"description": "Scale: " + ", ".join(SCALES), "data_type": "str", "default_value": "yo"},
        "root_hz": {"description": "Lowest note in Hz", "data_type": "f64", "default_value": 196.0},
        "octaves": {"description": "Pitch range in octaves", "data_type": "i32", "default_value": 2},
        "max_notes": {"description": "Maximum new notes per frame", "data_type": "i32", "default_value": 2},
        "max_rate": {"description": "Notes per second at full density", "data_type": "f64", "default_value": 4.0},
        "chord_bias": {"description": "Chance (0-1) that a note off the chord moves to a chord tone", "data_type": "f64", "default_value": 0.6},
        "run_threshold": {"description": "Flow length (0-1) from which a cell plays a run; above 1 = no runs",
                          "data_type": "f64",
                          "default_value": 0.6},
        "run_notes": {"description": "Notes added by a run", "data_type": "i32", "default_value": 2},
        "run_step": {"description": "Seconds between the notes of a run", "data_type": "f64", "default_value": 0.13},
        "run_gap": {"description": "Shortest time between the starts of two runs in seconds", "data_type": "f64", "default_value": 2.0},
        "rate": {"description": "onsets values per second (the frame rate)", "data_type": "f64", "default_value": 15.0},
        "seed": {"description": "Random seed for the chord leaning (0 = different every run)", "data_type": "i32", "default_value": 0},
    }

    def __init__(self, name: str):
        super().__init__(name, "ScaleQuantizer")
        grid = PortValueType(DataType.Float32, (-1, -1))
        _in(self, "onsets", PortValueType(DataType.Bool, (-1, -1)), self._on_onsets)
        _in(self, "strength", grid, lambda v: self._latch_grid("strength", v))
        _in(self, "flow", PortValueType(DataType.Float32, (-1, -1, 2)), lambda v: self._latch_grid("flow", v))
        _in(self, "density", F32, self._on_density)
        _in(self, "chord", ANY, self._on_chord)
        self._out = _out(self, "notes", NOTES)
        self._out_played = _out(self, "played", PortValueType(DataType.Bool, (-1, -1)))
        self._grids: dict[str, np.ndarray | None] = {"strength": None, "flow": None}
        self._density = 1.0
        self._chord = 0
        self._tokens = 1.0
        self._frame = 0
        self._runs: list[tuple[int, float, float, float]] = []  # (due frame, frequency, velocity, pan)
        self._last_run = -(10**9)  # frame of the last run's start
        self._rng = np.random.default_rng(int(self.properties["seed"]) or None)
        self._mirror()

    def _mirror(self):
        p = self.properties
        self._steps = SCALES[str(p["scale"])]
        self._octaves = max(1, int(p["octaves"]))
        self._root_hz = float(p["root_hz"])
        self._max_notes = max(1, int(p["max_notes"]))
        self._token_limit = float(self._max_notes)  # notes that can play at once
        self._rate = max(1e-3, float(p["rate"]))
        self._max_rate = max(0.0, float(p["max_rate"]))
        self._chord_bias = min(1.0, max(0.0, float(p["chord_bias"])))
        self._run_threshold = float(p["run_threshold"])
        self._run_notes = max(0, int(p["run_notes"]))
        self._run_frames = max(1, round(float(p["run_step"]) * self._rate))
        self._run_gap_frames = max(1, round(float(p["run_gap"]) * self._rate))

    def _latch_grid(self, key: str, values: list[PortValue]):
        self._grids[key] = values[0][-1].copy()  # kept until the next onsets

    def _on_density(self, values: list[PortValue]):
        self._density = min(1.0, max(0.0, float(values[0][-1])))

    def _on_chord(self, values: list[PortValue]):
        self._chord = int(np.asarray(values[0]).ravel()[-1])

    def _chord_tone(self, index: int) -> bool:
        n = len(self._steps)
        return (index - self._chord) % n in (0, 2, 4)

    def frequency(self, index: int) -> float:
        """Hz of a scale index counted from the root (index // len(scale) = octave)."""
        octave, i = divmod(index, len(self._steps))
        return self._root_hz * 2.0 ** ((12 * octave + self._steps[i]) / 12.0)

    def scale_index(self, row: int, rows: int) -> int:
        """Scale index for a grid row: the top row plays the highest note."""
        top = len(self._steps) * self._octaves
        index = round((rows - 1 - row) / max(1, rows - 1) * top)
        if not self._chord_tone(index) and self._rng.random() < self._chord_bias:
            near = [i for i in (index - 1, index + 1) if 0 <= i <= top and self._chord_tone(i)]
            if near:
                index = near[int(self._rng.integers(len(near)))]
        return index

    def _queue_run(self, index: int, velocity: float, pan: float, fx: float, fy: float):
        """Following notes through the chord tones, in the direction of the cell's motion."""
        horizontal = abs(fx) >= abs(fy)
        step = 1 if (fx > 0 if horizontal else fy < 0) else -1
        drift = (0.25 if fx > 0 else -0.25) if horizontal else 0.0
        top = len(self._steps) * (self._octaves + 1)
        added = 0
        while added < self._run_notes:
            index += step
            if not 0 <= index <= top:
                break
            if self._chord_tone(index):
                added += 1
                pan = max(-1.0, min(1.0, pan + drift))
                self._runs.append((self._frame + added * self._run_frames, self.frequency(index), velocity * 0.75 ** added, pan))

    def _on_onsets(self, values: list[PortValue]):
        for onsets in values[0]:
            self._frame += 1
            rows, cols = onsets.shape
            tokens = self._tokens + self._max_rate * self._density / self._rate
            self._tokens = tokens if tokens < self._token_limit else self._token_limit
            if self._runs:
                notes = [(f, v, p) for (due, f, v, p) in self._runs if due <= self._frame]
                self._runs = [r for r in self._runs if r[0] > self._frame]
            else:
                notes = []
            played = np.zeros((rows, cols), dtype=bool)

            # Most frames have no onset: skip the cell search then.
            cells = np.argwhere(onsets) if np.count_nonzero(onsets) else np.zeros((0, 2), np.intp)
            strength, flow = self._grids["strength"], self._grids["flow"]
            if strength is not None and strength.shape != (rows, cols):
                strength = None
            if flow is not None and flow.shape != (rows, cols, 2):
                flow = None
            if len(cells) and strength is not None:
                cells = cells[np.argsort(-strength[onsets], kind="stable")]  # strength[onsets] is in argwhere order
            for r, c in cells[: self._max_notes].tolist():
                if self._tokens < 1.0:
                    break
                self._tokens -= 1.0
                index = self.scale_index(r, rows)
                velocity = 0.7 if strength is None else 0.25 + 0.75 * float(strength[r, c])
                pan = -1.0 + 2.0 * c / max(1, cols - 1)
                notes.append((self.frequency(index), velocity, pan))
                played[r, c] = True
                if flow is not None and self._frame - self._last_run >= self._run_gap_frames:
                    fx, fy = float(flow[r, c, 0]), float(flow[r, c, 1])
                    if math.hypot(fx, fy) >= self._run_threshold:
                        self._last_run = self._frame
                        self._queue_run(index, velocity, pan, fx, fy)

            self._out_played.dispatch([played[np.newaxis]])
            if notes:
                self._out.dispatch([np.array(notes, dtype=np.float32)[np.newaxis]])

    def set_properties(self, properties: dict[str, PropertyDataType]):
        if "scale" in properties:
            scale = str(properties["scale"])
            if scale not in SCALES:
                raise ValueError(f"scale must be one of {sorted(SCALES)}")
            self.properties["scale"] = scale
        for key, kind in (("root_hz", float), ("octaves", int), ("max_notes", int), ("max_rate", float),
                          ("chord_bias", float), ("run_threshold", float), ("run_notes", int),
                          ("run_step", float), ("run_gap", float), ("rate", float)):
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
            category="Otoshigure",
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
        "threshold": {"description": "Relative change that counts as a new scene", "data_type": "f64", "default_value": 0.35},
        "cooldown": {"description": "Minimum seconds between automatic triggers", "data_type": "f64", "default_value": 30.0},
        "warmup": {"description": "Seconds of features before the first trigger", "data_type": "f64", "default_value": 5.0},
        "force_guard": {"description": "Minimum seconds between forced triggers", "data_type": "f64", "default_value": 2.0},
        "fast": {"description": "Fast average weight per update (0-1)", "data_type": "f64", "default_value": 0.3},
        "slow": {"description": "Slow average weight per update (0-1)", "data_type": "f64", "default_value": 0.02},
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
