"""Video pacing for the Nagare demo.

VideoPacer  clock ticks -> frames to read, so a clip plays at its own speed
"""

from __future__ import annotations

import numpy as np

from nonoha_core.data_type import DataType, PortValueType, PropertyDataType
from nonoha_core.node import BaseNode, NodeDoc
from nonoha_core.port import PortValue, StaticTypeInputPort, StaticTypeOutputPort

VIDEO_INFO = [
    PortValueType(DataType.Int32),  # width
    PortValueType(DataType.Int32),  # height
    PortValueType(DataType.Float32),  # fps
    PortValueType(DataType.Int32),  # frame_count
]


class VideoPacerNode(BaseNode):
    """Turn clock ticks into frame counts so a video file plays at its own frame rate."""

    @classmethod
    def describe(cls, properties=None):
        return NodeDoc(
            description=(
                "Counts the frames due at each clock tick, for VideoFileCapture.readout_count, "
                "so a file plays at its own speed: a 30 fps clip on a 15 Hz clock reads 2 "
                "frames per tick, a 24 fps one alternates 1 and 2 (nodes that keep the newest "
                "frame see one frame per tick). Ticks with no frame due (a clip slower than "
                "the clock) send nothing. One frame per tick until video_info arrives, or "
                "when the file reports no usable rate (outside 1-240 fps, as some "
                "variable-rate files do)."
            ),
            category="Nagare",
            inputs={
                "tick": "Clock ticks (any value; one per tick, e.g. Clock.times)",
                "video_info": "The loaded file's width, height, fps and frame count (VideoFileCapture.video_info)",
            },
            outputs={"count": "Frames to read now (VideoFileCapture.readout_count)"},
        )

    PROPERTIES = {
        "rate": {"description": "Clock ticks per second", "data_type": "f64", "default_value": 15.0},
    }

    def __init__(self, name: str):
        super().__init__(name, "VideoPacer")
        tick = StaticTypeInputPort("tick", [PortValueType(DataType.Any)])
        tick.subscribe(id(self), self._on_tick)
        info = StaticTypeInputPort("video_info", VIDEO_INFO)
        info.subscribe(id(self), self._on_video_info)
        self.inputs.update({"tick": tick, "video_info": info})
        self._out = StaticTypeOutputPort("count", [PortValueType(DataType.Int32)])
        self.outputs[self._out.name] = self._out
        self._fps: float | None = None  # the file's rate, when usable
        self._carry = 0.0
        self._mirror()

    def _mirror(self):
        rate = max(1e-3, float(self.properties["rate"]))
        self._frames_per_tick = self._fps / rate if self._fps else 1.0

    def _on_video_info(self, values: list[PortValue]):
        fps = float(np.asarray(values[2]).ravel()[-1])
        self._fps = fps if 1.0 <= fps <= 240.0 else None  # NaN fails both comparisons
        self._carry = 0.0  # a new file starts on its first frame
        self._mirror()

    def _on_tick(self, values: list[PortValue]):
        ticks = max(1, len(values[0])) if np.ndim(values[0]) else 1
        for _ in range(ticks):
            self._carry += self._frames_per_tick
            count = int(self._carry + 1e-9)
            self._carry -= count
            if count > 0:
                self._out.dispatch([np.array([count], dtype=np.int32)])

    def set_properties(self, properties: dict[str, PropertyDataType]):
        if "rate" in properties:
            self.properties["rate"] = float(properties["rate"])
        self._mirror()
        if self.parent_graph is not None:
            self.parent_graph.notify_node_updated(self)
