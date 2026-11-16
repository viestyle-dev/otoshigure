"""One-off generator for the Nagare graphs (nagare_core.vng and app.vng)."""

import json
import pathlib
import sys

ws = pathlib.Path(sys.argv[1])
vnf = ws / "flows" / "default.vnf"


def graph(nodes, inputs, outputs, edges):
    return {
        "properties": {},
        "nodes": {name: {"type": t, "properties": props} for name, (t, props) in nodes.items()},
        "inputs": {k: {"types": [v]} for k, v in inputs.items()},
        "outputs": {k: {"types": [v]} for k, v in outputs.items()},
        "edges": [{"source": s, "target": t} for s, t in edges],
    }


SR = 44100
LABELS = "motion_energy,flow_speed,flow_direction_rad,flow_coherence,moving_objects,fluctuation_beta,energy_0to1"

# --- nagare_core: frames in, music out (host-agnostic, portable nodes only) ---
core_nodes = {
    "OpticalFlowFarneback_1": ("OpticalFlowFarneback", {"downscale": 2, "winsize": 13}),
    "MotionGrid_1": ("MotionGrid", {"rows": 6, "cols": 8, "onset_threshold": 0.8, "smoothing": 0.4}),
    "BlobCounter_1": ("BlobCounter", {"min_area": 0.003}),
    "FluctuationAnalyzer_1": ("FluctuationAnalyzer", {"rate": 15.0, "window": 512, "hop": 15}),
    "AudioClock_1": ("AudioClock", {"sample_rate": SR, "block_size": 2205, "prefill_blocks": 12, "blocks_per_demand": 2}),
    "FluctuationLFO_1": ("FluctuationLFO", {"sample_rate": SR, "depth": 1.0}),
    "ScenePreset_1": ("ScenePreset", {"scene": "forest"}),
    "FlowToMusic_1": ("FlowToMusic", {"energy_ref": 2.0}),
    "ScaleQuantizer_1": ("ScaleQuantizer", {"octaves": 2, "max_notes": 2, "velocity_ref": 3.0}),
    "SceneChangeDetector_1": ("SceneChangeDetector", {"cooldown": 45.0, "warmup": 8.0}),
    "Oscillator_1": ("Oscillator", {"waveform": "saw", "amplitude": 0.0, "sample_rate": SR, "glide": 0.3}),
    "Oscillator_2": ("Oscillator", {"waveform": "saw", "amplitude": 0.0, "sample_rate": SR, "glide": 0.3}),
    "Oscillator_3": ("Oscillator", {"waveform": "triangle", "amplitude": 0.0, "sample_rate": SR, "glide": 0.3}),
    "Mixer_1": ("Mixer", {"inputs": 3, "channels": 1}),
    "ModFilter_1": ("ModFilter", {"mode": "lowpass", "cutoff": 800.0, "q": 0.9, "glide": 0.3, "sample_rate": SR}),
    "Panner_1": ("Panner", {"pan": 0.0, "sample_rate": SR}),
    "Noise_1": ("Noise", {"color": "pink", "amplitude": 0.0, "glide": 0.3, "sample_rate": SR}),
    "ModFilter_2": ("ModFilter", {"mode": "bandpass", "cutoff": 1200.0, "q": 0.8, "glide": 0.3, "sample_rate": SR}),
    "Panner_2": ("Panner", {"pan": 0.0, "glide": 0.5, "sample_rate": SR}),
    "PolyVoice_1": ("PolyVoice", {"voice": "chime", "decay": 2.5, "gain": 0.18, "max_voices": 12, "sample_rate": SR}),
    "Mixer_2": ("Mixer", {"inputs": 3, "channels": 2}),
    "Reverb_1": ("Reverb", {"room_size": 0.85, "damping": 0.45, "mix": 0.4, "sample_rate": SR}),
    "SoftClip_1": ("SoftClip", {"drive": 1.0, "channels": 2}),
}
core_inputs = {"frame": "u8[180x320]", "start": "bool", "demand": "bool", "scene": "str", "ai_json": "str"}
core_outputs = {
    "audio": "f32[2]", "primed": "bool", "trigger": "bool", "summary": "f32[7]", "scene": "str",
    "energy": "f32[6x8]", "onsets": "bool[6x8]", "vectors": "f32[6x8x2]",
    "count": "i32", "beta": "f32", "freqs": "f32[?]", "psd": "f32[?]", "notes": "f32[?x3]",
}
core_edges = [
    (".frame", "OpticalFlowFarneback_1.frame"),
    (".frame", "BlobCounter_1.frame"),
    ("OpticalFlowFarneback_1.flow", "MotionGrid_1.flow"),
    ("MotionGrid_1.mean_energy", "FluctuationAnalyzer_1.signal"),
    (".start", "AudioClock_1.start"),
    (".demand", "AudioClock_1.demand"),
    ("AudioClock_1.time", "FluctuationLFO_1.time"),
    ("FluctuationAnalyzer_1.beta", "FluctuationLFO_1.beta"),
    (".scene", "ScenePreset_1.@scene"),
    (".ai_json", "ScenePreset_1.ai_json"),
    ("ScenePreset_1.root_hz", "FlowToMusic_1.@root_hz"),
    ("ScenePreset_1.energy_gain", "FlowToMusic_1.@energy_gain"),
    ("ScenePreset_1.root_hz", "ScaleQuantizer_1.@root_hz"),
    ("ScenePreset_1.scale", "ScaleQuantizer_1.@scale"),
    ("ScenePreset_1.voice", "PolyVoice_1.@voice"),
    ("ScenePreset_1.noise_color", "Noise_1.@color"),
    ("ScenePreset_1.reverb_mix", "Reverb_1.mix"),
    ("MotionGrid_1.speed", "FlowToMusic_1.speed"),
    ("MotionGrid_1.direction", "FlowToMusic_1.direction"),
    ("MotionGrid_1.coherence", "FlowToMusic_1.coherence"),
    ("BlobCounter_1.count", "FlowToMusic_1.count"),
    ("FluctuationAnalyzer_1.beta", "FlowToMusic_1.beta"),
    ("FluctuationLFO_1.value", "FlowToMusic_1.lfo"),
    ("MotionGrid_1.mean_energy", "FlowToMusic_1.mean_energy"),
    ("MotionGrid_1.energy", "ScaleQuantizer_1.energy"),
    ("FlowToMusic_1.density", "ScaleQuantizer_1.density"),
    ("MotionGrid_1.onsets", "ScaleQuantizer_1.onsets"),
    ("FlowToMusic_1.summary", "SceneChangeDetector_1.features"),
    # pad: three oscillators -> mono mix -> low-pass -> center
    ("AudioClock_1.time", "Oscillator_1.time"),
    ("AudioClock_1.time", "Oscillator_2.time"),
    ("AudioClock_1.time", "Oscillator_3.time"),
    ("FlowToMusic_1.pad_freq0", "Oscillator_1.frequency"),
    ("FlowToMusic_1.pad_freq1", "Oscillator_2.frequency"),
    ("FlowToMusic_1.pad_freq2", "Oscillator_3.frequency"),
    ("FlowToMusic_1.pad_amp", "Oscillator_1.amplitude"),
    ("FlowToMusic_1.pad_amp", "Oscillator_2.amplitude"),
    ("FlowToMusic_1.pad_amp", "Oscillator_3.amplitude"),
    ("Oscillator_1.frames", "Mixer_1.in0"),
    ("Oscillator_2.frames", "Mixer_1.in1"),
    ("Oscillator_3.frames", "Mixer_1.in2"),
    ("Mixer_1.frames", "ModFilter_1.frames"),
    ("FlowToMusic_1.pad_cutoff", "ModFilter_1.cutoff"),
    ("ModFilter_1.frames", "Panner_1.frames"),
    # water / wind: noise -> band-pass -> panned with the flow
    ("AudioClock_1.time", "Noise_1.time"),
    ("FlowToMusic_1.noise_amp", "Noise_1.amplitude"),
    ("Noise_1.frames", "ModFilter_2.frames"),
    ("FlowToMusic_1.noise_cutoff", "ModFilter_2.cutoff"),
    ("ModFilter_2.frames", "Panner_2.frames"),
    ("FlowToMusic_1.noise_pan", "Panner_2.pan"),
    # chimes from grid onsets
    ("AudioClock_1.time", "PolyVoice_1.time"),
    ("ScaleQuantizer_1.notes", "PolyVoice_1.notes"),
    # mix -> reverb -> soft clip -> out
    ("Panner_1.frames", "Mixer_2.in0"),
    ("Panner_2.frames", "Mixer_2.in1"),
    ("PolyVoice_1.frames", "Mixer_2.in2"),
    ("Mixer_2.frames", "Reverb_1.frames"),
    ("Reverb_1.frames", "SoftClip_1.frames"),
    # outputs
    ("SoftClip_1.frames", ".audio"),
    ("AudioClock_1.primed", ".primed"),
    ("SceneChangeDetector_1.trigger", ".trigger"),
    ("FlowToMusic_1.summary", ".summary"),
    ("ScenePreset_1.scene", ".scene"),
    ("MotionGrid_1.energy", ".energy"),
    ("MotionGrid_1.onsets", ".onsets"),
    ("MotionGrid_1.vectors", ".vectors"),
    ("BlobCounter_1.count", ".count"),
    ("FluctuationAnalyzer_1.beta", ".beta"),
    ("FluctuationAnalyzer_1.freqs", ".freqs"),
    ("FluctuationAnalyzer_1.psd", ".psd"),
    ("ScaleQuantizer_1.notes", ".notes"),
]

INTERPRET_SCHEMA = {
    "type": "object",
    "properties": {
        "scene": {"type": "string", "enum": ["forest", "river", "crosswalk", "traffic"]},
        "mood": {"type": "string"},
        "caption": {"type": "string"},
    },
    "required": ["scene", "mood", "caption"],
}
INTERPRET_PROMPT = (
    "You are the conductor of a generative music installation that turns everyday "
    "and natural flows into sound. Look at the camera frame and the motion "
    "measurements, then choose the closest scene (forest, river, crosswalk or "
    "traffic), describe the mood in two or three words, and write one short, "
    "poetic caption in Japanese (at most 30 characters) about how the scene is flowing now. "
    "Do not make health or medical claims."
)

# --- app: desktop I/O around nagare_core ---------------------------------------------
app_nodes = {
    "StringValue_1": ("StringValue", {"default": "footage/test_sway.mp4", "dispatch_on_init": True}),
    "Clock_1": ("Clock", {"fs": 15.0, "pack_size": 1}),
    "RealNumberValue_1": ("RealNumberValue", {"value_type": "i32", "default": 1, "dispatch_on_init": False}),
    "VideoFileCapture_1": ("VideoFileCapture", {"width": 640, "height": 360, "loop": True}),
    "CameraCapture_1": ("CameraCapture", {"width": 640, "height": 360, "fps": 15.0}),
    "ValuesGate_1": ("ValuesGate", {"value_type_list": "u8[360x640x3]", "input_count": 2}),
    "Resize_1": ("Resize", {"width": 320, "height": 180, "channels": 3}),
    "CvtColor_1": ("CvtColor", {"code": "BGR2GRAY", "width": 320, "height": 180}),
    "Resize_2": ("Resize", {"width": 480, "height": 270, "channels": 3}),
    "Imencode_1": ("Imencode", {"format": "jpg", "quality": 70}),
    "GraphProxy_1": ("GraphProxy", {"graph_name": "nagare_core"}),
    "AudioDevicePlayStream_1": ("AudioDevicePlayStream", {
        "sample_rate": SR, "channels": 2, "buffer_duration": 1.0, "buffer_low_threshold": 0.3, "stream_latency": "high"}),
    "LLMInterpret_1": ("LLMInterpret", {
        "provider": "gemini", "prompt": INTERPRET_PROMPT, "labels": LABELS, "schema": json.dumps(INTERPRET_SCHEMA),
        "send_images": True, "min_interval_s": 20.0, "max_requests_per_day": 100, "max_tokens": 512}),
}
app_inputs = {"start": "bool", "stop": "bool", "source": "i8", "camera": "bool", "scene": "str",
              "interpret": "bool", "send_images": "bool", "video": "str"}
app_outputs = {"preview_jpeg": "u8[?]", "caption": "str", "ai_scene": "str", "mood": "str",
               "ai_error": "str", "ai_busy": "bool", "player_state": "str"}
app_edges = [
    ("StringValue_1.value", "VideoFileCapture_1.load"),  # default clip at start-up
    (".video", "VideoFileCapture_1.load"),  # clip chosen in the app (path under app.vng/data)
    (".start", "Clock_1.enabled"),
    ("Clock_1.times", "RealNumberValue_1.dispatch"),
    ("RealNumberValue_1.value", "VideoFileCapture_1.readout_count"),
    (".camera", "CameraCapture_1.@enabled"),
    ("VideoFileCapture_1.frame", "ValuesGate_1.in_0"),
    ("CameraCapture_1.frame", "ValuesGate_1.in_1"),
    (".source", "ValuesGate_1.index"),
    ("ValuesGate_1.out", "Resize_1.src"),
    ("Resize_1.dst", "CvtColor_1.src"),
    ("CvtColor_1.dst", "GraphProxy_1.frame"),
    ("ValuesGate_1.out", "Resize_2.src"),
    ("Resize_2.dst", "Imencode_1.image"),
    ("Imencode_1.buf", ".preview_jpeg"),
    (".start", "GraphProxy_1.start"),
    (".scene", "GraphProxy_1.scene"),
    ("GraphProxy_1.audio", "AudioDevicePlayStream_1.frames"),
    ("GraphProxy_1.primed", "AudioDevicePlayStream_1.play"),
    ("AudioDevicePlayStream_1.buffer_low", "GraphProxy_1.demand"),
    (".stop", "AudioDevicePlayStream_1.stop"),
    ("AudioDevicePlayStream_1.state", ".player_state"),
    ("GraphProxy_1.summary", "LLMInterpret_1.features"),
    ("Imencode_1.buf", "LLMInterpret_1.image"),
    ("GraphProxy_1.trigger", "LLMInterpret_1.trigger"),
    (".interpret", "LLMInterpret_1.trigger"),
    (".send_images", "LLMInterpret_1.@send_images"),
    ("LLMInterpret_1.json", "GraphProxy_1.ai_json"),
    ("LLMInterpret_1.out_caption", ".caption"),
    ("LLMInterpret_1.out_scene", ".ai_scene"),
    ("LLMInterpret_1.out_mood", ".mood"),
    ("LLMInterpret_1.error", ".ai_error"),
    ("LLMInterpret_1.busy", ".ai_busy"),
]

for name, g in (("nagare_core", graph(core_nodes, core_inputs, core_outputs, core_edges)),
                ("app", graph(app_nodes, app_inputs, app_outputs, app_edges))):
    path = vnf / "graphs" / f"{name}.vng" / "graph.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(g, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", path, len(g["nodes"]), "nodes", len(g["edges"]), "edges")

(vnf / "flow.json").write_text(json.dumps({"graphs": ["nagare_core", "app"]}, indent=2) + "\n", encoding="utf-8")
print("wrote flow.json")
