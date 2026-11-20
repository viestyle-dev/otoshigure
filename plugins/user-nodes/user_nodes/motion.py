"""Motion events for the Nagare demo.

MotionOnsets  cells whose motion rises well above their own recent level
"""

from __future__ import annotations

import math

import numpy as np

from nonoha_core.data_type import DataType, PortValueType, PropertyDataType
from nonoha_core.node import BaseNode, NodeDoc
from nonoha_core.port import PortValue, StaticTypeInputPort, StaticTypeOutputPort

GRID = PortValueType(DataType.Float32, (-1, -1))
VECTORS = PortValueType(DataType.Float32, (-1, -1, 2))


class MotionOnsetsNode(BaseNode):
    """Onsets relative to each cell's own recent motion, with each cell's flow direction."""

    @classmethod
    def describe(cls, properties=None):
        return NodeDoc(
            description=(
                "Finds onsets relative to each cell's own recent motion (its average over "
                "baseline_seconds): a cell fires when its energy exceeds rise x baseline + "
                "floor and re-arms once it falls below rearm x baseline + floor / 2. A "
                "canopy in a breeze and a waterfall both give onsets on their surges, where "
                "a fixed threshold gives none on the one and a flood on the other. When "
                "the whole grid's 1 s average stays a third under its baseline (a "
                "calmer clip), the baselines fall 4 times faster. Also "
                "passes each cell's flow direction, weighted by how coherent it is. "
                "Evaluated once both energy and vectors of a frame have arrived, in "
                "either order."
            ),
            category="Nagare",
            inputs={
                "energy": "Motion energy per cell (MotionGrid.energy)",
                "vectors": "Mean flow (dx, dy) per cell (MotionGrid.vectors)",
            },
            outputs={
                "onsets": "True for cells that just rose, bool[rows x cols]",
                "strength": "How much of each cell's motion is new, 0-1: (energy - baseline) / energy",
                "flow": "Per-cell mean flow / energy: the direction, with length = coherence 0-1",
            },
        )

    PROPERTIES = {
        "rise": {"description": "Energy over the cell's baseline that fires an onset (ratio)", "data_type": "f64", "default_value": 1.8},
        "rearm": {"description": "Ratio to the baseline below which the cell can fire again", "data_type": "f64", "default_value": 1.2},
        "floor": {"description": "Smallest rise in pixels per frame (ignores flicker in still areas)", "data_type": "f64", "default_value": 0.03},
        "baseline_seconds": {"description": "Time constant of each cell's baseline in seconds", "data_type": "f64", "default_value": 4.0},
        "rate": {"description": "energy values per second (the frame rate)", "data_type": "f64", "default_value": 15.0},
    }

    def __init__(self, name: str):
        super().__init__(name, "MotionOnsets")
        energy = StaticTypeInputPort("energy", [GRID])
        energy.subscribe(id(self), self._on_energy)
        vectors = StaticTypeInputPort("vectors", [VECTORS])
        vectors.subscribe(id(self), self._on_vectors)
        self.inputs.update({"energy": energy, "vectors": vectors})
        self._out_onsets = StaticTypeOutputPort("onsets", [PortValueType(DataType.Bool, (-1, -1))])
        self._out_strength = StaticTypeOutputPort("strength", [GRID])
        self._out_flow = StaticTypeOutputPort("flow", [VECTORS])
        for port in (self._out_onsets, self._out_strength, self._out_flow):
            self.outputs[port.name] = port
        self._baseline: np.ndarray | None = None
        self._armed: np.ndarray | None = None
        self._mean = 0.0  # the whole grid's short average
        # The latest energy and vectors not yet evaluated (one frame's pair).
        self._energy: np.ndarray | None = None
        self._vectors: np.ndarray | None = None
        self._mirror()

    def _mirror(self):
        p = self.properties
        self._rise = float(p["rise"])
        self._rearm = float(p["rearm"])
        self._floor = max(0.0, float(p["floor"]))
        rate = max(1e-3, float(p["rate"]))
        frames = max(1e-3, float(p["baseline_seconds"]) * rate)
        self._k = 1.0 - math.exp(-1.0 / frames)
        self._k_fall = 1.0 - math.exp(-4.0 / frames)
        self._k_mean = 1.0 - math.exp(-1.0 / rate)  # the grid's 1 s average

    # MotionGrid sends energy, then vectors; evaluating once both are in uses the
    # frame's own direction (an onset's previous vectors are still small).
    def _on_energy(self, values: list[PortValue]):
        self._energy = np.maximum(values[0][-1], 0.0, dtype=np.float32)  # a new array
        self._evaluate()

    def _on_vectors(self, values: list[PortValue]):
        vectors = values[0][-1]
        # Kept past this dispatch only when the energy has not come yet.
        self._vectors = vectors if self._energy is not None else vectors.copy()
        self._evaluate()

    def _evaluate(self):
        energy, vectors = self._energy, self._vectors
        if energy is None or vectors is None:
            return
        self._energy = self._vectors = None
        baseline = self._baseline
        # sum / size: the value of mean() without its overhead (48 cells)
        mean = float(energy.sum() / energy.size)
        if baseline is None or baseline.shape != energy.shape:
            self._baseline = energy.copy()
            self._armed = np.ones(energy.shape, dtype=bool)
            self._mean = mean
            baseline = self._baseline
        armed = self._armed
        self._mean += self._k_mean * (mean - self._mean)

        onsets = armed & (energy > self._rise * baseline + self._floor)
        armed ^= onsets  # onsets are armed cells: clear them
        armed |= energy < self._rearm * baseline + 0.5 * self._floor
        rise = energy - baseline
        strength = rise / (energy + 1e-9)
        np.maximum(strength, 0.0, out=strength)
        np.minimum(strength, 1.0, out=strength)  # clip(0, 1)
        # The baselines are averages, so the grid's short average sits near theirs;
        # a third below it for a while means a calmer scene, not one cell's lull.
        calmer = 1.5 * self._mean < float(baseline.sum() / baseline.size)
        rise *= self._k_fall if calmer else self._k
        baseline += rise

        if vectors.shape[:2] == energy.shape:
            flow = vectors / np.maximum(energy, self._floor + 1e-6)[..., np.newaxis]
            length = np.hypot(flow[..., 0], flow[..., 1])
            flow *= (1.0 / np.maximum(length, 1.0))[..., np.newaxis]  # coherence is at most 1
        else:
            flow = np.zeros((*energy.shape, 2), dtype=np.float32)

        # The quantizer reads strength and flow when the onsets arrive: send them first.
        # Both are new float32 arrays (energy is float32), so no copy is needed.
        self._out_flow.dispatch([flow[np.newaxis]])
        self._out_strength.dispatch([strength[np.newaxis]])
        self._out_onsets.dispatch([onsets[np.newaxis]])

    def set_properties(self, properties: dict[str, PropertyDataType]):
        for key in self.PROPERTIES:
            if key in properties:
                self.properties[key] = float(properties[key])
        self._mirror()
        if self.parent_graph is not None:
            self.parent_graph.notify_node_updated(self)
