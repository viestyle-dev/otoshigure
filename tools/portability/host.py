"""A minimal host: build graphs from graph.json with nonoha-core only.

It follows what a runtime does (create ports, create nodes, apply
properties, connect edges, then activate) without any engine, web server or
device. Plugins are registered through their ``register_portable_nodes``.
"""

from __future__ import annotations

import json
import pathlib
import sys

from nonoha_core.data_type import name_to_port_value_type
from nonoha_core.node import BaseNodeFlow, BaseNodeGraph
from nonoha_core.node_registry import NodeRegistry
from nonoha_core.nodes import register_nodes as register_core_nodes
from nonoha_core.port import StaticTypeInputPort, StaticTypeOutputPort

WORKSPACE = pathlib.Path(__file__).resolve().parents[2]
PLUGINS = ("cv-nodes", "audio-nodes", "user-nodes")


def portable_registry() -> NodeRegistry:
    for plugin in PLUGINS:
        root = str(WORKSPACE / "plugins" / plugin)
        if root not in sys.path:
            sys.path.insert(0, root)
    import audio_nodes
    import cv_nodes
    import user_nodes

    registry = NodeRegistry()
    register_core_nodes(registry)
    for module in (cv_nodes, audio_nodes, user_nodes):
        module.register_portable_nodes(registry)
    return registry


def _split(key: str) -> tuple[str, str]:
    node, _, port = key.partition(".")
    return node, port


def build_graph(
    flow: BaseNodeFlow,
    registry: NodeRegistry,
    name: str,
    overrides: dict[str, dict] | None = None,
) -> BaseNodeGraph:
    path = WORKSPACE / "flows" / "default.vnf" / "graphs" / f"{name}.vng" / "graph.json"
    model = json.loads(path.read_text(encoding="utf-8"))
    graph = BaseNodeGraph(name, model.get("properties", {}))
    flow.add_graph(graph)

    for port_name, spec in model["inputs"].items():
        graph.add_input_port(StaticTypeInputPort(port_name, [name_to_port_value_type(t) for t in spec["types"]]))
    for port_name, spec in model["outputs"].items():
        graph.add_output_port(StaticTypeOutputPort(port_name, [name_to_port_value_type(t) for t in spec["types"]]))

    for node_name, spec in model["nodes"].items():
        node = registry.create_node(spec["type"], node_name)
        graph.add_node(node)
        props = dict(spec.get("properties", {}))
        props.update((overrides or {}).get(spec["type"], {}))
        if props:
            node.set_properties(props)

    for edge in model["edges"]:
        src_node, src_port = _split(edge["source"])
        dst_node, dst_port = _split(edge["target"])
        if not src_node:
            graph.connect_input_to_node(src_port, dst_node, dst_port)
        elif not dst_node:
            graph.connect_node_to_output(src_node, src_port, dst_port)
        else:
            graph.connect_nodes(src_node, src_port, dst_node, dst_port)
    return graph


def activate(graph: BaseNodeGraph) -> None:
    for node in graph.nodes.values():
        node._do_activate()
