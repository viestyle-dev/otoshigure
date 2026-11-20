"""Fluctuation analysis and synthesis: measure 1/f^beta, then reproduce it.

FluctuationAnalyzer estimates how a control signal (e.g. the motion energy of
leaves or water) fluctuates: the log-log slope of its power spectrum gives
the exponent beta of 1/f^beta (0 = white, 1 = "1/f", 2 = brown).
FluctuationLFO generates a control signal with the same kind of
fluctuation, so the music breathes the way the scene moves.
"""

from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.signal import get_window, welch

from nonoha_core.data_type import DataType, PortValueType, PropertyDataType
from nonoha_core.node import BaseNode, NodeDoc
from nonoha_core.port import PortValue, StaticTypeInputPort, StaticTypeOutputPort

F32 = PortValueType(DataType.Float32)
F64 = PortValueType(DataType.Float64)
F32_VEC = PortValueType(DataType.Float32, (-1,))


def _port_in(node, name, vtype, cb):
    port = StaticTypeInputPort(name, [vtype])
    port.subscribe(id(node), cb)
    node.inputs[name] = port
    return port


def _port_out(node, name, vtype):
    port = StaticTypeOutputPort(name, [vtype])
    node.outputs[name] = port
    return port


def spectral_slope(x: np.ndarray, rate: float, f_lo: float, f_hi: float) -> tuple[float, float, np.ndarray, np.ndarray]:
    """Return (beta, dominant_hz, freqs, psd) of signal ``x`` sampled at ``rate``.

    beta is minus the slope of log10(psd) vs log10(f) over [f_lo, f_hi].
    """
    x = np.nan_to_num(x - np.nanmean(x))  # once per analysis (not per sample)
    nperseg = min(len(x), max(16, len(x) // 4))
    freqs, psd = welch(x, fs=rate, nperseg=nperseg, detrend="linear")
    band = (freqs > 0) & (freqs >= f_lo) & (freqs <= f_hi) & (psd > 0)
    if band.sum() < 3:
        return float("nan"), float("nan"), freqs, psd
    slope, _ = np.polyfit(np.log10(freqs[band]), np.log10(psd[band]), 1)
    positive = freqs > 0
    dominant = float(freqs[positive][np.argmax(psd[positive])]) if positive.any() else float("nan")
    return float(-slope), dominant, freqs, psd


class _FixedLengthSpectrum:
    """:func:`spectral_slope` for one signal length, rate and band, as a matrix product.

    welch(x, nperseg=N, detrend="linear") averages |rfft(hann * detrend(segment))|^2
    over half-overlapping segments. Removing the least-squares line and windowing
    are linear, so with the DFT they are one matrix: the spectra of all segments
    are ``segments @ transform``. The log-log fit over the band is a dot product
    with the centered log frequencies. Same results as spectral_slope up to
    rounding (~1e-14), at about a fifteenth of the time; the analyzer uses it
    once its window is full (until then the length changes at every analysis).
    """

    def __init__(self, n: int, rate: float, f_lo: float, f_hi: float):
        self.key = (n, rate, f_lo, f_hi)
        nperseg = min(n, max(16, n // 4))
        self._nperseg = nperseg
        self._step = nperseg - nperseg // 2  # welch's default overlap: half a segment
        window = get_window("hann", nperseg)
        t = np.arange(nperseg, dtype=np.float64)
        line = np.stack([t, np.ones(nperseg)], axis=1)
        detrend = np.eye(nperseg) - line @ np.linalg.pinv(line)
        self._transform = np.fft.rfft(window[:, None] * detrend, axis=0).T.copy()  # (nperseg, nfreq)
        # Density scaling, doubled for the one-sided spectrum (not DC, not Nyquist).
        weights = np.full(self._transform.shape[1], 2.0 / (rate * float(window @ window)))
        weights[0] *= 0.5
        if nperseg % 2 == 0:
            weights[-1] *= 0.5
        self._weights = weights
        self.freqs = np.fft.rfftfreq(nperseg, 1.0 / rate)
        self.freqs_f32 = self.freqs.astype(np.float32)[np.newaxis]
        self._band = (self.freqs > 0) & (self.freqs >= f_lo) & (self.freqs <= f_hi)
        log_freqs = np.log10(self.freqs[self._band])
        self._centered = log_freqs - log_freqs.mean()
        self._spread = float(self._centered @ self._centered)

    def __call__(self, x: np.ndarray) -> tuple[float, float, np.ndarray, np.ndarray]:
        x = np.nan_to_num(x - np.nanmean(x))
        spectra = sliding_window_view(x, self._nperseg)[:: self._step] @ self._transform
        psd = spectra.real**2
        psd += spectra.imag**2
        psd = psd.mean(axis=0)
        psd *= self._weights
        dominant = float(self.freqs[1 + np.argmax(psd[1:])])  # freqs[0] is 0 Hz
        in_band = psd[self._band]
        if len(in_band) >= 3 and bool((in_band > 0).all()):
            slope = float(self._centered @ np.log10(in_band)) / self._spread
        else:  # some band power is 0: fit the rest as spectral_slope does
            band = self._band & (psd > 0)
            if band.sum() < 3:
                return float("nan"), float("nan"), self.freqs, psd
            slope, _ = np.polyfit(np.log10(self.freqs[band]), np.log10(psd[band]), 1)
        return float(-slope), dominant, self.freqs, psd


class FluctuationAnalyzerNode(BaseNode):
    """Estimate the 1/f^beta exponent and dominant rate of a control signal."""

    @classmethod
    def describe(cls, properties=None):
        return NodeDoc(
            description=(
                "Measures how a control signal fluctuates. Keeps the last "
                "'window' samples and, every 'hop' samples, fits the log-log "
                "slope of its power spectrum: beta ~ 0 white, ~1 '1/f', ~2 brown."
            ),
            category="Fluctuation",
            inputs={"signal": "Control signal (e.g. motion energy per video frame)"},
            outputs={
                "beta": "Exponent of 1/f^beta (NaN until the window has enough samples)",
                "dominant": "Frequency with the most power, in Hz",
                "freqs": "Spectrum frequencies in Hz (for plotting)",
                "psd": "log10 power spectrum (for plotting)",
                "fill": "How full the analysis window is, 0-1",
            },
        )

    PROPERTIES = {
        "rate": {"description": "Sample rate of the input signal in Hz", "data_type": "f64", "default_value": 15.0},
        "window": {"description": "Analysis window in samples", "data_type": "i32", "default_value": 512},
        "hop": {"description": "Samples between analyses", "data_type": "i32", "default_value": 15},
        "f_lo": {"description": "Lowest frequency of the slope fit (Hz)", "data_type": "f64", "default_value": 0.05},
        "f_hi": {"description": "Highest frequency of the slope fit (Hz)", "data_type": "f64", "default_value": 3.0},
        "min_fill": {"description": "Minimum window fill (0-1) before reporting", "data_type": "f64", "default_value": 0.25},
    }

    def __init__(self, name: str):
        super().__init__(name, "FluctuationAnalyzer")
        _port_in(self, "signal", F32, self._on_signal)
        self._out_beta = _port_out(self, "beta", F32)
        self._out_dominant = _port_out(self, "dominant", F32)
        self._out_freqs = _port_out(self, "freqs", F32_VEC)
        self._out_psd = _port_out(self, "psd", F32_VEC)
        self._out_fill = _port_out(self, "fill", F32)
        p = self.properties
        self._buffer = np.zeros(int(p["window"]))  # ring buffer
        self._pos = 0  # next write index
        self._count = 0  # samples received (saturates at window)
        self._since = 0
        self._hop = max(1, int(p["hop"]))
        self._rate = float(p["rate"])
        self._f_lo = float(p["f_lo"])
        self._f_hi = float(p["f_hi"])
        self._min_fill = float(p["min_fill"])
        self._spectrum: _FixedLengthSpectrum | None = None
        # One-value outputs, rewritten per analysis (valid during the dispatch).
        self._fill_value = np.zeros(1, dtype=np.float32)
        self._beta_value = np.zeros(1, dtype=np.float32)
        self._dominant_value = np.zeros(1, dtype=np.float32)

    def _on_signal(self, values: list[PortValue]):
        x = values[0]  # (batch,) scalar control values
        n = len(x)
        window = len(self._buffer)
        if n >= window:
            self._buffer[:] = x[-window:]
            self._pos = 0
        else:
            end = self._pos + n
            if end <= window:
                self._buffer[self._pos:end] = x
            else:
                split = window - self._pos
                self._buffer[self._pos:] = x[:split]
                self._buffer[: n - split] = x[split:]
            self._pos = end % window
        self._count = min(window, self._count + n)
        self._since += n
        if self._since < self._hop:
            return
        self._since = 0
        fill = self._count / window
        self._fill_value[0] = fill
        self._out_fill.dispatch([self._fill_value])
        if fill < self._min_fill:
            return
        # Oldest-to-newest view of the window (one copy per analysis, not per sample).
        if self._count < window:
            ordered = self._buffer[: self._count]
            beta, dominant, freqs, psd = spectral_slope(ordered, self._rate, self._f_lo, self._f_hi)
            freqs_f32 = freqs.astype(np.float32)[np.newaxis]
        else:
            ordered = np.concatenate((self._buffer[self._pos :], self._buffer[: self._pos]))
            spectrum = self._spectrum
            key = (window, self._rate, self._f_lo, self._f_hi)
            if spectrum is None or spectrum.key != key:
                spectrum = self._spectrum = _FixedLengthSpectrum(*key)
            beta, dominant, freqs, psd = spectrum(ordered)
            freqs_f32 = spectrum.freqs_f32
        self._beta_value[0] = beta
        self._out_beta.dispatch([self._beta_value])
        self._dominant_value[0] = dominant
        self._out_dominant.dispatch([self._dominant_value])
        self._out_freqs.dispatch([freqs_f32])
        self._out_psd.dispatch([np.log10(np.maximum(psd, 1e-12)).astype(np.float32)[np.newaxis]])

    def set_properties(self, properties: dict[str, PropertyDataType]):
        if "rate" in properties:
            self.properties["rate"] = self._rate = float(properties["rate"])
        if "f_lo" in properties:
            self.properties["f_lo"] = self._f_lo = float(properties["f_lo"])
        if "f_hi" in properties:
            self.properties["f_hi"] = self._f_hi = float(properties["f_hi"])
        if "min_fill" in properties:
            self.properties["min_fill"] = self._min_fill = float(properties["min_fill"])
        if "hop" in properties:
            self.properties["hop"] = self._hop = max(1, int(properties["hop"]))
        if "window" in properties:
            window = max(32, int(properties["window"]))
            if window != len(self._buffer):
                self._buffer = np.zeros(window)
                self._pos = 0
                self._count = 0
            self.properties["window"] = window
        if self.parent_graph is not None:
            self.parent_graph.notify_node_updated(self)


class FluctuationLFONode(BaseNode):
    """Control noise whose spectrum follows 1/f^beta (beta can change live).

    Sum of first-order random processes with time constants spaced by
    octaves; each component's variance scales with tau^(beta-1), which gives
    a 1/f^beta spectrum between the shortest and longest time constant. The
    construction holds for 0 < beta < 2, so beta is kept within 0.2-1.8.
    """

    BETA_RANGE = (0.2, 1.8)

    @classmethod
    def describe(cls, properties=None):
        return NodeDoc(
            description=(
                "Slow control noise with a 1/f^beta spectrum (beta from "
                "FluctuationAnalyzer, or fixed). One value per clock block; "
                "roughly unit amplitude, scaled by 'depth'."
            ),
            category="Fluctuation",
            inputs={
                "time": "Block clock (f64 per-sample time, e.g. from AudioClock)",
                "beta": "Exponent, kept within 0.2-1.8 (1 = '1/f'); NaN keeps the previous value",
            },
            outputs={"value": "Fluctuation, about -depth..+depth"},
        )

    PROPERTIES = {
        "beta": {"description": "Initial exponent", "data_type": "f64", "default_value": 1.0},
        "depth": {"description": "Output scale", "data_type": "f64", "default_value": 1.0},
        "shortest": {"description": "Shortest time constant in seconds", "data_type": "f64", "default_value": 0.1},
        "octaves": {"description": "Number of octave-spaced components", "data_type": "i32", "default_value": 8},
        "sample_rate": {"description": "Sample rate of the clock in Hz", "data_type": "i32", "default_value": 44100},
        "seed": {"description": "Random seed (0 = different every run)", "data_type": "i32", "default_value": 0},
    }

    def __init__(self, name: str):
        super().__init__(name, "FluctuationLFO")
        _port_in(self, "time", F64, self._on_time)
        _port_in(self, "beta", F32, self._on_beta)
        self._out = _port_out(self, "value", F32)
        p = self.properties
        self._beta = self._clip(float(p["beta"]))
        self._rng = np.random.default_rng()
        self._state = np.zeros(int(p["octaves"]))
        self._noise = np.zeros_like(self._state)
        self._value = np.zeros(1, dtype=np.float32)  # the output, rewritten per block
        self._depth = float(p["depth"])
        self._mirror()

    def _mirror(self):
        p = self.properties
        self._taus = float(p["shortest"]) * 2.0 ** np.arange(len(self._state))
        self._inv_sr = 1.0 / float(p["sample_rate"])
        self._coeff_key: tuple[int, float] | None = None  # (block length, beta) of the coefficients
        self._decay = self._innovation = self._taus  # replaced before first use

    def _clip(self, beta: float) -> float:
        lo, hi = self.BETA_RANGE
        return min(hi, max(lo, beta))

    def _on_beta(self, values: list[PortValue]):
        beta = float(values[0][-1])
        if np.isfinite(beta):
            self._beta = self._clip(beta)

    def _coefficients(self, n: int, beta: float):
        """Per-block decay and innovation scale; recomputed only when n or beta change."""
        taus = self._taus
        decay = np.exp(-(n * self._inv_sr) / taus)
        # Stationary variance of each component is sigma^2; scale innovations so it holds.
        sigma = taus ** ((beta - 1.0) / 2.0)
        sigma /= np.sqrt(np.dot(sigma, sigma))
        sigma *= np.sqrt(1.0 - decay * decay)
        self._decay, self._innovation = decay, sigma
        self._coeff_key = (n, beta)

    def _on_time(self, values: list[PortValue]):
        n = len(values[0])
        if n == 0:
            return
        beta = self._beta
        if self._coeff_key != (n, beta):
            self._coefficients(n, beta)
        noise = self._rng.standard_normal(out=self._noise)
        noise *= self._innovation
        state = self._state
        state *= self._decay
        state += noise
        self._value[0] = float(state.sum()) * self._depth
        self._out.dispatch([self._value])

    def set_properties(self, properties: dict[str, PropertyDataType]):
        if "depth" in properties:
            self.properties["depth"] = self._depth = float(properties["depth"])
        if "shortest" in properties:
            self.properties["shortest"] = float(properties["shortest"])
        if "beta" in properties:
            beta = float(properties["beta"])
            self.properties["beta"] = beta
            self._beta = self._clip(beta)
        if "sample_rate" in properties:
            self.properties["sample_rate"] = int(properties["sample_rate"])
        if "octaves" in properties:
            octaves = max(1, int(properties["octaves"]))
            self.properties["octaves"] = octaves
            self._state = np.zeros(octaves)
            self._noise = np.zeros(octaves)
        self._mirror()
        if "seed" in properties:
            seed = int(properties["seed"])
            self.properties["seed"] = seed
            self._rng = np.random.default_rng(seed if seed else None)
        if self.parent_graph is not None:
            self.parent_graph.notify_node_updated(self)
