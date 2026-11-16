"""Write editor layouts (settings.json) for the Nagare demo graphs.

Engine nodes and graph ports: layered layout with waypoint-routed long edges
(layered_layout.py). Display and input editor nodes sit outside the $graph
frame. Run with the engine stopped.

usage: python build_nagare_layout.py <workspace> <node_shapes.json>
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from layered_layout import edge_id, layout  # noqa: E402

WS = Path(sys.argv[1])
SHAPES = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
GRAPHS = WS / "flows/default.vnf/graphs"

# Sizes measured in the editor at zoom 1 (without the rate slot).
MEASURED = {
    "OpticalFlowFarneback_1": (176, 81), "MotionGrid_1": (176, 200), "BlobCounter_1": (176, 120),
    "FluctuationAnalyzer_1": (176, 160), "AudioClock_1": (176, 109), "FluctuationLFO_1": (176, 93),
    "ScenePreset_1": (181, 224), "FlowToMusic_1": (217, 308), "ScaleQuantizer_1": (176, 157),
    "SceneChangeDetector_1": (176, 101), "Oscillator_1": (176, 109), "Oscillator_2": (176, 109),
    "Oscillator_3": (176, 109), "Mixer_1": (176, 109), "ModFilter_1": (176, 109), "Panner_1": (176, 93),
    "Noise_1": (176, 117), "ModFilter_2": (176, 109), "Panner_2": (176, 93), "PolyVoice_1": (176, 125),
    "Mixer_2": (176, 109), "Reverb_1": (176, 93), "SoftClip_1": (176, 81),
}


# Outputs previewed inside the node (settings.json nodes.<name>.preview); a
# preview adds about this much height to the node.
PREVIEWS = {"nagare_core": {"BlobCounter_1": "mask", "MotionGrid_1": "energy"}}
PREVIEW_H = 108


def estimated_sizes(graph, shapes, previews=()):
    """Size from port counts, for nodes not measured (fits the measured ones within ~5 px)."""
    connected_props = {}
    for e in graph["edges"]:
        node, _, port = e["target"].partition(".")
        if port.startswith("@"):
            connected_props.setdefault(node, set()).add(port)
    sizes = {}
    for name, shape in shapes.items():
        if name in MEASURED:
            w, h = MEASURED[name]
            sizes[name] = (w, h + (PREVIEW_H if name in previews else 0))
            continue
        rows = max(16 * len(shape["inputs"]), 19.8 * len(shape["outputs"]))
        props = len(connected_props.get(name, ()))
        sizes[name] = (176, round(41 + rows + (20 if shape["props"] else 0) + 24 * props))
    return sizes


def build(name):
    graph = json.loads((GRAPHS / f"{name}.vng/graph.json").read_text(encoding="utf-8"))
    shapes = SHAPES[name]
    previews = PREVIEWS.get(name, {})
    result = layout(graph, shapes, estimated_sizes(graph, shapes, previews))
    for node, port in previews.items():
        result["nodes"][node]["preview"] = port
    return result["nodes"], result["editor_edges"], result["width"], result["height"], result["geometry"]


def editor_node(nodes, node_id, node_type, x, y, data=None, size=None, label=None):
    entry = {"type": node_type, "x": round(x), "y": round(y)}
    if label:
        entry["label"] = label
    if size:
        entry["width"], entry["height"] = size
    if data:
        entry["data"] = data
    nodes[node_id] = entry


def connect(edges, source, source_handle, target, target_handle):
    edges[edge_id(source, source_handle, target, target_handle)] = {
        "source": source,
        "sourceHandle": source_handle,
        "target": target,
        "targetHandle": target_handle,
    }


def write(name, nodes, edges):
    path = GRAPHS / f"{name}.vng/editors/nonoha-editor/models/settings.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"nodes": nodes, "editor_edges": edges}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    wps = sum(1 for k in nodes if k.startswith("$wp:"))
    print(f"wrote {path} ({len(nodes)} nodes, {wps} waypoints, {len(edges)} editor edges)")


# --- nagare_core -------------------------------------------------------------------
nodes, edges, width, height, geometry = build("nagare_core")
# Monitors go below the frame, under their source (absolute coordinates; the
# frame is at (20, 20)), left to right without overlapping.
BELOW = 20 + height + 60
ts = {"xLength": 450, "graphWidth": 380, "graphHeight": 160, "recordOnOpen": True}
view = lambda key: {"view": key, "settings": {}}  # PluginViewNode data
monitors = [
    # (id suffix, type, data, label, [(source, sourceHandle, targetHandle)], size or width)
    ("ncmean", "FastTimeSeriesGraphNode", {**ts, "yMin": 0}, "motion energy (internal)",
     [("MotionGrid_1", "mean_energy", "series")], 420),
    ("ncflow", "PluginViewNode", view("cv_nodes/flow-overlay"), "flow (internal)",
     [("MotionGrid_1", "vectors", "vectors")], (360, 260)),
    ("ncstage", "PluginViewNode", view("user_nodes/nagare-stage"), "stage",
     [("$output:energy", None, "energy"), ("$output:onsets", None, "onsets"), ("$output:vectors", None, "vectors"),
      ("$output:count", None, "count"), ("$output:scene", None, "scene")], (480, 300)),
    ("ncloglog", "PluginViewNode", view("user_nodes/fluctuation-loglog"), "fluctuation (log-log)",
     [("$output:freqs", None, "freqs"), ("$output:psd", None, "psd"), ("$output:beta", None, "beta")], (420, 300)),
    ("ncbeta", "FastTimeSeriesGraphNode", {**ts, "yMin": 0, "yMax": 2}, "beta (1/f exponent)",
     [("$output:beta", None, "series")], 420),
    ("nclfo", "FastTimeSeriesGraphNode", {**ts, "yMin": -2.5, "yMax": 2.5}, "1/f LFO (internal)",
     [("FluctuationLFO_1", "value", "series")], 420),
    ("ncpad", "FastTimeSeriesGraphNode", {**ts, "yMin": 0}, "pad level (internal)",
     [("FlowToMusic_1", "pad_amp", "series")], 420),
    ("nclevel", "PluginViewNode", view("builtin/level-meter"), "audio level",
     [("$output:audio", None, "frames")], (220, 300)),
]
placed_right = 40
for suffix, ntype, data, label, links, size in sorted(
    monitors, key=lambda m: geometry[m[4][-1][0]][0]
):
    gx, gy, gw, gh = geometry[links[-1][0]]
    w = size[0] if isinstance(size, tuple) else size
    x = max(20 + gx + gw - 40, placed_right)
    nid = f"$editor:{ntype}_{suffix}"
    editor_node(nodes, nid, ntype, x, BELOW, data, size if isinstance(size, tuple) else None, label=label)
    placed_right = x + w + 40
    for source, source_handle, target_handle in links:
        connect(edges, source, source_handle, nid, target_handle)
write("nagare_core", nodes, edges)

# --- app -----------------------------------------------------------------------------
nodes, edges, width, height, geometry = build("app")
X = 20 + width + 80
editor_node(nodes, "$editor:ImageDisplayNode_appprev", "ImageDisplayNode", X, 40,
            {"decodeFormat": "auto", "colorOrder": "rgb"}, (400, 300), "preview")
connect(edges, "$output:preview_jpeg", None, "$editor:ImageDisplayNode_appprev", "image")
for i, port in enumerate(("caption", "ai_scene", "mood", "ai_error")):
    nid = f"$editor:ValuesLogDisplayNode_app{port.replace('_', '')}"
    editor_node(nodes, nid, "ValuesLogDisplayNode", X + 440, 40 + i * 180, {"maxEntries": 50}, (320, 150),
                port.replace("_", " "))
    connect(edges, f"$output:{port}", None, nid, "values")
editor_node(nodes, "$editor:ValuesListDisplayNode_appstate", "ValuesListDisplayNode", X, 380, None, (200, 110),
            label="player state")
connect(edges, "$output:player_state", None, "$editor:ValuesListDisplayNode_appstate", "values")
# Controls left of the frame, level with the input port they drive.
controls = [
    ("TriggerNode", "appstart", "trigger", "start", {"boolValue": True}),
    ("TriggerNode", "appstop", "trigger", "stop", {"boolValue": True}),
    ("NumberInputNode", "appsource", "value", "source", {"inputValue": "0", "inputValueType": 1}),
    ("StringInputNode", "appscene", "value", "scene", {"inputValue": "forest"}),
    ("TriggerNode", "appinterpret", "trigger", "interpret", {"boolValue": True}),
    ("StringInputNode", "appvideo", "value", "video", {"inputValue": "footage/test_sway.mp4"}),
]
CONTROL_H = 150  # rendered height of the input controls (~130) plus a gap
next_y = -10**9
for ntype, suffix, handle, port, data in sorted(controls, key=lambda c: geometry[f"$input:{c[3]}"][1]):
    nid = f"$editor:{ntype}_{suffix}"
    px, py, _pw, _ph = geometry[f"$input:{port}"]
    y = max(20 + py - 20, next_y)
    editor_node(nodes, nid, ntype, 20 + px - 280, y, data, label=port)
    next_y = y + CONTROL_H
    connect(edges, nid, handle, f"$input:{port}", None)
write("app", nodes, edges)
