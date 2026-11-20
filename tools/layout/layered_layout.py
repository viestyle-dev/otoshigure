"""Layered (Sugiyama-style) layout of a nonoha graph for nonoha-editor.

- Layers left to right; sources are pulled right next to their first consumer,
  $input ports sit just before their consumer, $output ports just after their
  producer.
- Edges that span several layers get one dummy per crossed layer; dummies of
  the same source port are shared, so fan-outs read as one bus.
- Order within layers by barycenter sweeps, then y by iterative alignment
  to the connected handles.
- Dummies become editor waypoints ($wp:...), referenced by editor_edges.
- Everything is placed on the editor's grid, so what it writes is what a drag
  in the editor would leave.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict

# The editor's grid (nonoha-editor src/lib/graph/grid.ts). A node's top-left is
# on a multiple of ROW. Its ports are in rows of ROW: inputs and outputs side by
# side from PORTS_TOP below the node's top, then the "Properties" row and one
# row per shown property; a port is in the middle of its row. A graph port node
# is three rows across with its ports in the middle. A waypoint is stored as
# its center, in the middle of a row. A port with several values has a row per
# value under its own (a shape's "input_rows" / "output_rows": rows per port).
ROW = 20
PORTS_TOP = 2 * ROW
PORT_SIZE = 3 * ROW
BADGE = 48  # rate slot shown at >= 100% zoom
GAP_X = 6 * ROW
GAP_NODE = 2 * ROW
TOP = 4 * ROW


def snap(value: float) -> int:
    """`value` on the nearest grid line."""
    return math.floor(value / ROW + 0.5) * ROW


def rows(size: float) -> int:
    """`size` up to whole rows."""
    return math.ceil(size / ROW) * ROW


def row_center(value: float) -> int:
    """`value` on the nearest row's middle (where ports and waypoints are)."""
    return snap(value - ROW / 2) + ROW // 2


def port_rows(shape: dict, side: str) -> list[int]:
    """Rows each port of `side` ("input" / "output") takes: its own and one per value when it has several."""
    return shape.get(f"{side}_rows") or [1] * len(shape[f"{side}s"])


# Nodes that show their value under their ports (two rows for one line of it)
VALUE_NODES = {"RealNumberValue", "ComplexNumberValue", "StringValue", "ArrayValue"}


def body_rows(shape: dict) -> int:
    """Rows between the header and the properties: the ports (inputs and
    outputs side by side) and, on a value node, its value."""
    ports = max(sum(port_rows(shape, "input")), sum(port_rows(shape, "output")))
    return ports + (2 if shape["type"] in VALUE_NODES else 0)


def split(endpoint: str) -> tuple[str, str]:
    node, _, rest = endpoint.partition(".")
    return node, rest


class Item:
    def __init__(self, key, kind, width, height, layer):
        self.key = key  # node id ("Node", "$input:x", "$output:x") or ("dummy", src, layer)
        self.kind = kind  # "node" | "input" | "output" | "dummy"
        self.width = width
        self.height = height
        self.layer = layer
        self.order = 0.0
        self.y = 0.0
        self.preds: list[tuple[Item, float, float]] = []  # (item, its handle dy, my handle dy)
        self.succs: list[tuple[Item, float, float]] = []


def layout(graph: dict, shapes: dict, sizes: dict) -> dict:
    nodes = list(graph["nodes"])
    edges = []
    for e in graph["edges"]:
        s_node, s_port = split(e["source"])
        t_node, t_port = split(e["target"])
        s = s_node or f"$input:{s_port}"
        t = t_node or f"$output:{t_port}"
        edges.append((s, s_port if s_node else None, t, t_port if t_node else None))

    def width_of(n):
        if n.startswith("$"):
            return PORT_SIZE
        return rows(sizes.get(n, (176, 100))[0] + BADGE)

    def height_of(n):
        if n.startswith("$"):
            return PORT_SIZE
        return rows(sizes.get(n, (176, 100))[1])

    def out_dy(n, port):
        if n.startswith("$"):
            return PORT_SIZE / 2
        outs = shapes[n]["outputs"]
        i = outs.index(port) if port in outs else 0
        return PORTS_TOP + sum(port_rows(shapes[n], "output")[:i]) * ROW + ROW / 2

    def in_dy(n, port):
        if n.startswith("$"):
            return PORT_SIZE / 2
        shape = shapes[n]
        base = port.split(".")[0]
        if base.startswith("@"):
            # Below the port rows and the "Properties" row; of the properties, the connected ones show
            shown = [p for p in shape["props"] if p in connected_props[n]]
            k = shown.index(base) if base in shown else 0
            return PORTS_TOP + (body_rows(shape) + 1 + k) * ROW + ROW / 2
        ins = shape["inputs"]
        j = ins.index(base) if base in ins else 0
        return PORTS_TOP + sum(port_rows(shape, "input")[:j]) * ROW + ROW / 2

    connected_props = defaultdict(set)
    for _, _, t, tp in edges:
        if tp and tp.startswith("@"):
            connected_props[t].add(tp.split(".")[0])

    # --- feedback edges -----------------------------------------------------------
    # Depth-first from the graph inputs (then from nodes without inputs): an
    # edge back to a node on the current path closes a loop (e.g. a player's
    # buffer_low -> demand). Those are drawn right to left below the graph and
    # ignored for layering, so the main flow still reads left to right.
    out_edges = defaultdict(list)
    for e in edges:
        out_edges[e[0]].append(e)
    has_node_input = {t for s, _, t, _ in edges if not s.startswith("$")}
    back: set[tuple] = set()
    state: dict[str, int] = {}

    def dfs(n):
        state[n] = 1
        for e in out_edges[n]:
            t = e[2]
            if t.startswith("$output:"):
                continue
            if state.get(t) == 1:
                back.add(e)
            elif t not in state:
                dfs(t)
        state[n] = 2

    starts = [e[0] for e in edges if e[0].startswith("$input:")]
    starts += [n for n in nodes if n not in has_node_input]
    starts += nodes
    for n in starts:
        if n not in state:
            dfs(n)
    forward_edges = [e for e in edges if e not in back]

    # --- layers -------------------------------------------------------------------
    preds = defaultdict(set)
    succs = defaultdict(set)
    for s, _, t, _ in forward_edges:
        if not s.startswith("$") and not t.startswith("$"):
            preds[t].add(s)
            succs[s].add(t)
    layer: dict[str, int] = {}

    def longest(n):
        if n in layer:
            return layer[n]
        layer[n] = 0  # guards against any loop missed above
        d = 0
        for p in preds[n]:
            d = max(d, longest(p) + 1)
        layer[n] = d
        return d

    for n in nodes:
        longest(n)
    # Graph inputs form the leftmost layer; nodes start one layer to the right.
    # Outputs sit one layer after their producer (short export edges).
    for n in nodes:
        layer[n] += 1
    for s, _, t, _ in edges:
        if s.startswith("$input:"):
            layer[s] = 0
    for s, _, t, _ in edges:
        if t.startswith("$output:"):
            layer[t] = max(layer.get(t, -1), layer[s] + 1)
    low = min(layer.values())
    for k in layer:
        layer[k] -= low

    items: dict[object, Item] = {}
    for n, l in layer.items():
        kind = "input" if n.startswith("$input:") else "output" if n.startswith("$output:") else "node"
        items[n] = Item(n, kind, width_of(n), height_of(n), l)

    # --- dummies (shared per source port and layer) ----------------------------------
    chains: dict[tuple, list] = {}  # edge -> dummy keys
    for edge in forward_edges:
        s, sp, t, tp = edge
        a, b = items[s], items[t]
        prev, prev_dy = a, out_dy(s, sp) if sp else PORT_SIZE / 2
        chain = []
        for l in range(a.layer + 1, b.layer):
            key = ("dummy", s, sp, l)
            d = items.get(key)
            if d is None:
                d = items[key] = Item(key, "dummy", 0, ROW, l)  # a waypoint: one row
            if not any(p is prev for p, _, _ in d.preds):
                d.preds.append((prev, prev_dy, ROW / 2))
                prev.succs.append((d, ROW / 2, prev_dy))
            chain.append(key)
            prev, prev_dy = d, ROW / 2
        t_dy = in_dy(t, tp) if tp else PORT_SIZE / 2
        b.preds.append((prev, prev_dy, t_dy))
        prev.succs.append((b, t_dy, prev_dy))
        chains[edge] = chain

    layers: dict[int, list[Item]] = defaultdict(list)
    for it in items.values():
        layers[it.layer].append(it)
    n_layers = max(layers) + 1
    for l in range(n_layers):
        for i, it in enumerate(layers[l]):
            it.order = i

    # --- ordering: barycenter sweeps ------------------------------------------------------
    def bary(it, side):
        nbrs = it.preds if side == "pred" else it.succs
        if not nbrs:
            return it.order
        return sum(n.order for n, _, _ in nbrs) / len(nbrs)

    for sweep in range(24):
        rng = range(1, n_layers) if sweep % 2 == 0 else range(n_layers - 2, -1, -1)
        side = "pred" if sweep % 2 == 0 else "succ"
        for l in rng:
            ls = layers[l]
            ls.sort(key=lambda it: (bary(it, side), it.order))
            for i, it in enumerate(ls):
                it.order = i

    # --- y: align to connected handles, keep order and spacing ------------------------
    def gap(a, b):
        # Waypoints of a bus sit on adjacent rows; a row is left free beside a node
        dummies = (a.kind == "dummy") + (b.kind == "dummy")
        return (GAP_NODE, ROW, 0)[dummies]

    for l in range(n_layers):
        y = TOP
        for it in layers[l]:
            it.y = y
            y += it.height + GAP_NODE

    def place(ls, desired):
        # Closest positions to `desired` that keep order and gaps (pool-adjacent-violators).
        blocks = []  # [start index, end index, top]
        for i, it in enumerate(ls):
            blocks.append([i, i, desired[i]])
            while len(blocks) > 1:
                p, c = blocks[-2], blocks[-1]
                need = p[2] + sum(ls[k].height + gap(ls[k], ls[k + 1]) for k in range(p[0], p[1] + 1))
                if c[2] >= need:
                    break
                # merge: block top = mean of members' desired tops (shifted to block start)
                members = range(p[0], c[1] + 1)
                offsets, off = [], 0.0
                for k in members:
                    offsets.append(off)
                    if k < c[1]:
                        off += ls[k].height + gap(ls[k], ls[k + 1])
                top = sum(desired[k] - offsets[k - p[0]] for k in members) / len(offsets)
                blocks[-2:] = [[p[0], c[1], top]]
        for start, end, top in blocks:
            y = max(snap(top), TOP)
            for k in range(start, end + 1):
                ls[k].y = y
                if k < end:
                    y += ls[k].height + gap(ls[k], ls[k + 1])

    for it_round in range(30):
        forward = it_round % 2 == 0
        rng = range(1, n_layers) if forward else range(n_layers - 2, -1, -1)
        for l in rng:
            ls = layers[l]
            desired = []
            for it in ls:
                nbrs = it.preds if forward else it.succs
                if forward and not nbrs:
                    nbrs = it.succs
                if not forward and not nbrs:
                    nbrs = it.preds
                if nbrs:
                    desired.append(sum(n.y + ndy - mdy for n, ndy, mdy in nbrs) / len(nbrs))
                else:
                    desired.append(it.y)
            place(ls, desired)
    # Keep everything below the frame header.
    shift = TOP - min(it.y for it in items.values())
    for it in items.values():
        it.y += shift

    # --- x ----------------------------------------------------------------------------------
    col_x, x = [], 2 * ROW
    for l in range(n_layers):
        col_x.append(x)
        w = max((it.width for it in layers[l] if it.kind != "dummy"), default=PORT_SIZE)
        x += w + GAP_X
    total_width = x

    settings_nodes = {}
    for it in items.values():
        if it.kind == "dummy":
            continue
        entry = {"type": "BasicEngineNode" if it.kind == "node" else "BasicPortNode", "x": col_x[it.layer], "y": int(it.y)}
        settings_nodes[it.key] = entry

    # Waypoints: one per dummy, in the middle of its column and of the dummy's
    # row. The editor keeps a waypoint's center.
    wp_ids = {}
    for key, it in items.items():
        if it.kind != "dummy":
            continue
        layer_w = max((o.width for o in layers[it.layer] if o.kind != "dummy"), default=PORT_SIZE)
        _, src, port, l = key
        wp_id = f"$wp:{src}_{port or 'out'}_{l}".replace(".", "_")
        wp_ids[key] = wp_id
        settings_nodes[wp_id] = {
            "type": "WaypointNode",
            "x": row_center(col_x[l] + layer_w / 2),
            "y": int(it.y) + ROW // 2,
        }

    bottom_y = max(it.y + it.height for it in items.values() if it.kind != "dummy")
    for k, edge in enumerate(sorted(back)):
        s, sp, t, tp = edge
        a, b = items[s], items[t]
        lane = int(bottom_y) + (2 + k) * ROW + ROW // 2  # one row per loop, below the graph
        right = col_x[a.layer] + a.width + 30
        left = col_x[b.layer] - 30
        ids = []
        for j, x_c in enumerate((right, left)):
            wp_id = f"$wp:back_{s}_{sp or 'out'}_{j}".replace(".", "_")
            settings_nodes[wp_id] = {"type": "WaypointNode", "x": row_center(x_c), "y": lane}
            ids.append(wp_id)
        wp_ids[("back",) + edge] = None
        chains[edge] = ids

    editor_edges = {}
    for edge, chain in chains.items():
        if not chain:
            continue
        s, sp, t, tp = edge
        editor_edges[edge_id(s, sp, t, tp)] = {
            "source": s,
            "sourceHandle": sp,
            "target": t,
            "targetHandle": tp,
            "waypoints": [k if isinstance(k, str) else wp_ids[k] for k in chain],
        }

    bottom = max(it.y + it.height for it in items.values()) + ROW * len(back) + (2 * ROW if back else 0)
    settings_nodes["$graph"] = {"x": ROW, "y": ROW, "width": rows(total_width), "height": rows(bottom + 3 * ROW)}
    geometry = {
        it.key: (col_x[it.layer], it.y, it.width, it.height)
        for it in items.values()
        if it.kind != "dummy"
    }
    return {
        "nodes": settings_nodes,
        "editor_edges": editor_edges,
        "width": rows(total_width),
        "height": rows(bottom + 3 * ROW),
        "geometry": geometry,
    }


def edge_id(source, source_handle, target, target_handle):
    sh = source_handle.replace(".", ":") if source_handle else None
    th = target_handle.replace(".", ":") if target_handle else None
    s = f"{source}:{sh}" if sh else source
    t = f"{target}:{th}" if th else target
    return f"{s}-{t}"


if __name__ == "__main__":
    import sys

    g = json.load(open(sys.argv[1], encoding="utf-8"))
    shapes = json.load(open(sys.argv[2], encoding="utf-8"))[sys.argv[3]]
    result = layout(g, shapes, {})
    print(json.dumps({k: v for k, v in result["nodes"].items() if not k.startswith("$wp")}, indent=1)[:3000])
    print(len([k for k in result["nodes"] if k.startswith("$wp")]), "waypoints", result["width"], result["height"])
