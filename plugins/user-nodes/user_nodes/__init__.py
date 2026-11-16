"""user-nodes: app-specific nodes for the Nagare demo (all portable)."""

from nonoha_core.node_registry import NodeRegistry


def register_portable_nodes(registry: NodeRegistry):
    """Register all nodes; none of them touches a device or a file."""
    from .fluctuation import FluctuationAnalyzerNode, FluctuationLFONode
    from .music import FlowToMusicNode, ScaleQuantizerNode, SceneChangeDetectorNode, ScenePresetNode

    registry.register_node("FluctuationAnalyzer", FluctuationAnalyzerNode)
    registry.register_node("FluctuationLFO", FluctuationLFONode)
    registry.register_node("FlowToMusic", FlowToMusicNode)
    registry.register_node("ScaleQuantizer", ScaleQuantizerNode)
    registry.register_node("ScenePreset", ScenePresetNode)
    registry.register_node("SceneChangeDetector", SceneChangeDetectorNode)


def register_nodes(registry: NodeRegistry):
    """Plugin-host entry point (same set as the portable one)."""
    register_portable_nodes(registry)
