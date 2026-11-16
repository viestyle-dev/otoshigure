"""Layered (Sugiyama-style) layout of a nonoha graph for nonoha-editor.

- Layers left to right; sources are pulled right next to their first consumer,
  $input ports sit just before their consumer, $output ports just after their
  producer.
- Edges that span several layers get one dummy per crossed layer; dummies of
  the same source port are shared, so fan-outs read as one bus.
- Order within layers by barycenter sweeps, then y by iterative alignment
  to the connected handles.
- Dummies become editor waypoints ($wp:...), referenced by editor_edges.
"""

from __future__ import annotations

import json
from collections import defaultdict

# Rendered geometry of nonoha-editor nodes (measured at zoom 1).
OUT_FIRST, OUT_PITCH = 47, 19.8
IN_FIRST, IN_PITCH = 45, 16.0
PROP_FROM_BOTTOM, PROP_PITCH = 40, 24
PORT_SIZE = 64
BADGE = 48  # rate slot shown at >= 100% zoom
WAYPOINT_HALF = 12
GAP_X = 120
GAP_NODE = 34
GAP_DUMMY = 18
DUMMY_H = 8
TOP = 70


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
        return sizes.get(n, (176, 100))[0] + BADGE

    def height_of(n):
        if n.startswith("$"):
            return PORT_SIZE
        return sizes.get(n, (176, 100))[1]

    def out_dy(n, port):
        if n.startswith("$"):
            return PORT_SIZE / 2
        outs = shapes[n]["outputs"]
        i = outs.index(port) if port in outs else 0
        return OUT_FIRST + i * OUT_PITCH

    def in_dy(n, port):
        if n.startswith("$"):
            return PORT_SIZE / 2
        shape = shapes[n]
        base = port.split(".")[0]
        if base.startswith("@"):
            props = shape["props"]
            k = props.index(base) if base in props else 0
            return height_of(n) - PROP_FROM_BOTTOM + k * PROP_PITCH
        ins = shape["inputs"]
        j = ins.index(base) if base in ins else 0
        return IN_FIRST + j * IN_PITCH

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
                d = items[key] = Item(key, "dummy", 0, DUMMY_H, l)
            if not any(p is prev for p, _, _ in d.preds):
                d.preds.append((prev, prev_dy, DUMMY_H / 2))
                prev.succs.append((d, DUMMY_H / 2, prev_dy))
            chain.append(key)
            prev, prev_dy = d, DUMMY_H / 2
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
        return GAP_DUMMY if a.kind == "dummy" or b.kind == "dummy" else GAP_NODE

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
            y = max(top, TOP)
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
    col_x, x = [], 40.0
    for l in range(n_layers):
        col_x.append(x)
        w = max((it.width for it in layers[l] if it.kind != "dummy"), default=60)
        x += w + GAP_X
    total_width = x

    settings_nodes = {}
    for it in items.values():
        if it.kind == "dummy":
            continue
        entry = {"type": "BasicEngineNode" if it.kind == "node" else "BasicPortNode", "x": round(col_x[it.layer]), "y": round(it.y)}
        settings_nodes[it.key] = entry

    # Waypoints: one per dummy, centered in its column at the dummy's y.
    wp_ids = {}
    for key, it in items.items():
        if it.kind != "dummy":
            continue
        layer_w = max((o.width for o in layers[it.layer] if o.kind != "dummy"), default=60)
        _, src, port, l = key
        wp_id = f"$wp:{src}_{port or 'out'}_{l}".replace(".", "_")
        wp_ids[key] = wp_id
        cy = it.y + DUMMY_H / 2
        settings_nodes[wp_id] = {
            "type": "WaypointNode",
            "x": round(col_x[l] + layer_w / 2 - WAYPOINT_HALF),
            "y": round(cy - WAYPOINT_HALF),
        }

    bottom_y = max(it.y + it.height for it in items.values() if it.kind != "dummy")
    for k, edge in enumerate(sorted(back)):
        s, sp, t, tp = edge
        a, b = items[s], items[t]
        lane = bottom_y + 40 + 24 * k
        right = col_x[a.layer] + a.width + 30
        left = col_x[b.layer] - 30
        ids = []
        for j, x_c in enumerate((right, left)):
            wp_id = f"$wp:back_{s}_{sp or 'out'}_{j}".replace(".", "_")
            settings_nodes[wp_id] = {"type": "WaypointNode", "x": round(x_c - WAYPOINT_HALF), "y": round(lane - WAYPOINT_HALF)}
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

    bottom = max(it.y + it.height for it in items.values()) + 24 * len(back) + (40 if back else 0)
    settings_nodes["$graph"] = {"x": 20, "y": 20, "width": round(total_width), "height": round(bottom + 60)}
    geometry = {
        it.key: (col_x[it.layer], it.y, it.width, it.height)
        for it in items.values()
        if it.kind != "dummy"
    }
    return {"nodes": settings_nodes, "editor_edges": editor_edges, "width": total_width, "height": bottom + 60, "geometry": geometry}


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
