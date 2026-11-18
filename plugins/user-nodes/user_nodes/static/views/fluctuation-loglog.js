// fluctuation-loglog: a power spectrum on log-log axes with its 1/f^beta fit
// (nonoha view SDK 1).
//
// Plain ES module without imports: the engine serves it as a static file and
// the browser imports it directly. Helpers are top-level functions.
//
// Inputs (last batch row of each value is shown)
//   freqs  f32 [N] frequencies in Hz (bins at f <= 0 are skipped)
//   psd    f32 [N] log10 power per bin
//   beta   f32 scalar, optional: the fitted exponent; NaN = no fit yet
// The fit is drawn as a line of slope -beta through the center of the
// points, next to dashed 1/f and 1/f^2 references through the same center.

const DASH = [4, 4]
const SOLID = []
const SUPERSCRIPT = { "-": "⁻", 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹", ".": "·" }

/**
 * Points (log10 f, psd) for bins with f > 0 and finite values into xs/ys.
 * Returns the number of points.
 */
function collectLogLog(freqs, psd, n, xs, ys) {
  let count = 0
  for (let i = 0; i < n; ++i) {
    const f = freqs[i]
    const p = psd[i]
    if (f > 0 && isFinite(f) && isFinite(p)) {
      xs[count] = Math.log10(f)
      ys[count] = p
      ++count
    }
  }
  return count
}

/** Mean point of xs/ys[0..n) -> out {x, y}. */
function centroid(xs, ys, n, out) {
  let sx = 0
  let sy = 0
  for (let i = 0; i < n; ++i) {
    sx += xs[i]
    sy += ys[i]
  }
  out.x = n > 0 ? sx / n : 0
  out.y = n > 0 ? sy / n : 0
  return out
}

/** Ticks 1-2-5 per decade within [fMin, fMax] (decades only when crowded). */
function logTicks(fMin, fMax, maxTicks) {
  const ticks = []
  if (!(fMin > 0) || !(fMax > fMin)) return ticks
  const d0 = Math.floor(Math.log10(fMin))
  const d1 = Math.ceil(Math.log10(fMax))
  for (const mantissas of [[1, 2, 5], [1]]) {
    ticks.length = 0
    for (let d = d0; d <= d1; ++d) {
      for (const m of mantissas) {
        const f = Number((m * Math.pow(10, d)).toPrecision(12))
        if (f >= fMin * (1 - 1e-9) && f <= fMax * (1 + 1e-9)) ticks.push(f)
      }
    }
    if (ticks.length <= maxTicks) return ticks
  }
  const stride = Math.ceil(ticks.length / maxTicks)
  return ticks.filter((_, i) => i % stride === 0)
}

/** 0.05, 0.5, 2, 15, 1.5k */
function formatHz(f) {
  if (f >= 1000) return `${Number((f / 1000).toFixed(1))}k`
  if (f >= 1) return String(Number(f.toFixed(1)))
  return String(Number(f.toPrecision(2)))
}

/** "10⁻³" for exponent -3 (half decades as 10^-2.5 -> "10⁻²·⁵"). */
function powerOfTen(exponent) {
  let s = "10"
  for (const ch of String(Number(exponent.toFixed(1)))) s += SUPERSCRIPT[ch] || ch
  return s
}

/**
 * Y range [lo, hi] (log10 units, half-decade steps) that holds [min, max];
 * the current range is kept unless the data leaves it or uses much less of it.
 */
function stableRange(min, max, range) {
  const fits = range.lo <= min && range.hi >= max
  const roomy = range.lo < min - 1.5 || range.hi > max + 1.5
  if (fits && !roomy && range.hi > range.lo) return range
  range.lo = Math.floor(min * 2) / 2 + 0 // + 0 turns -0 into 0
  range.hi = Math.ceil(max * 2) / 2 + 0
  if (range.hi - range.lo < 1) {
    range.lo -= 0.5
    range.hi += 0.5
  }
  return range
}

function readArray(value) {
  if (!value || !value.array || !(value.array instanceof Float32Array || value.array instanceof Float64Array)) return null
  const shape = value.shape
  const length = shape.length >= 2 ? shape[shape.length - 1] : shape[0] || 0
  const rows = shape.length >= 2 ? shape[0] : 1
  if (length <= 0 || rows <= 0 || value.array.length < rows * length) return null
  return { array: value.array, offset: (rows - 1) * length, length }
}

export default {
  sdk: 1,
  id: "fluctuation-loglog",
  title: "Fluctuation (log-log)",
  description: "Power spectrum on log-log axes with the fitted 1/f^beta line and 1/f, 1/f² references.",
  inputs: [
    { name: "freqs", accepts: ["f32[?]", "f64[?]"], delivery: "latest", description: "Frequency of each bin in Hz" },
    { name: "psd", accepts: ["f32[?]", "f64[?]"], delivery: "latest", description: "log10 power per bin" },
    { name: "beta", accepts: ["f32", "f64"], delivery: "latest", optional: true, description: "Fitted exponent of 1/f^beta (NaN = not yet)" },
  ],
  settings: {},
  size: { width: 360, height: 240 },
  suits: [{ node: "FluctuationAnalyzer", port: "psd" }],
  mount(el, ctx) {
    const canvas = document.createElement("canvas")
    canvas.style.display = "block"
    el.appendChild(canvas)
    const g = canvas.getContext("2d")

    let width = 0
    let height = 0
    let dpr = 1
    let theme = ctx.theme
    let font = ""
    let smallFont = ""

    let freqs = new Float64Array(0)
    let freqCount = 0
    let psd = new Float64Array(0)
    let psdCount = 0
    let beta = NaN
    let betaKey = NaN
    let betaLabel = "β —"

    let xs = new Float64Array(0)
    let ys = new Float64Array(0)
    const center = { x: 0, y: 0 }
    const yRange = { lo: 0, hi: 0 }
    const plot = { x: 0, y: 0, w: 0, h: 0 }
    // Cached ticks (recomputed when the axis ranges change).
    let xKey = ""
    let xTicks = []
    let xLabels = []
    let yKey = ""
    let yTicks = []
    let yLabels = []

    function applyTheme() {
      font = `400 10px ${theme.fontFamily}`
      smallFont = `500 12px ${theme.fontFamily}`
    }

    function setSize(w, h) {
      width = Math.max(0, w)
      height = Math.max(0, h)
      dpr = window.devicePixelRatio || 1
      canvas.style.width = `${width}px`
      canvas.style.height = `${height}px`
      canvas.width = Math.max(1, Math.round(width * dpr))
      canvas.height = Math.max(1, Math.round(height * dpr))
      plot.x = 44
      plot.y = 22
      plot.w = Math.max(0, width - plot.x - 10)
      plot.h = Math.max(0, height - plot.y - 22)
    }

    function store(value, which) {
      const v = readArray(value)
      if (!v) return
      const target = which === "freqs" ? freqs : psd
      const buffer = target.length >= v.length ? target : new Float64Array(v.length)
      for (let i = 0; i < v.length; ++i) buffer[i] = v.array[v.offset + i]
      if (which === "freqs") {
        freqs = buffer
        freqCount = v.length
      } else {
        psd = buffer
        psdCount = v.length
      }
      ctx.requestFrame(draw)
    }

    function px(x, x0, x1) {
      return plot.x + ((x - x0) / (x1 - x0)) * plot.w
    }
    function py(y) {
      return plot.y + (1 - (y - yRange.lo) / (yRange.hi - yRange.lo)) * plot.h
    }

    /** Line of `slope` through the center, across [x0, x1] (clipped by the caller). */
    function slopeLine(slope, x0, x1) {
      g.moveTo(px(x0, x0, x1), py(center.y + slope * (x0 - center.x)))
      g.lineTo(px(x1, x0, x1), py(center.y + slope * (x1 - center.x)))
    }

    /** Label at the right end of a slope line, kept inside the plot. */
    function slopeLabel(text, slope, x0, x1) {
      let x = x1
      let y = center.y + slope * (x1 - center.x)
      if (y < yRange.lo && slope < 0) {
        // Leaves through the bottom: label where it crosses.
        x = center.x + (yRange.lo - center.y) / slope
        y = yRange.lo
      }
      g.fillText(text, Math.min(plot.x + plot.w - 2, px(x, x0, x1) - 2), Math.max(plot.y + 10, Math.min(plot.y + plot.h - 2, py(y) - 3)))
    }

    function draw() {
      if ((window.devicePixelRatio || 1) !== dpr) setSize(width, height)
      g.setTransform(canvas.width / Math.max(1, width), 0, 0, canvas.height / Math.max(1, height), 0, 0)
      g.fillStyle = theme.background
      g.fillRect(0, 0, width, height)
      g.font = font
      if (plot.w <= 0 || plot.h <= 0) return

      const n = freqCount === psdCount ? freqCount : 0
      if (xs.length < n) {
        xs = new Float64Array(n)
        ys = new Float64Array(n)
      }
      const count = n > 0 ? collectLogLog(freqs, psd, n, xs, ys) : 0
      if (count < 2) {
        g.fillStyle = theme.textMuted
        g.textAlign = "center"
        g.textBaseline = "middle"
        g.fillText(n > 0 ? "Not enough positive frequencies" : "Waiting for freqs and psd…", width / 2, height / 2)
        return
      }
      let x0 = Infinity
      let x1 = -Infinity
      let yMin = Infinity
      let yMax = -Infinity
      for (let i = 0; i < count; ++i) {
        if (xs[i] < x0) x0 = xs[i]
        if (xs[i] > x1) x1 = xs[i]
        if (ys[i] < yMin) yMin = ys[i]
        if (ys[i] > yMax) yMax = ys[i]
      }
      if (!(x1 > x0)) {
        x0 -= 0.5
        x1 += 0.5
      }
      stableRange(yMin, yMax, yRange)
      centroid(xs, ys, count, center)

      // Axes and grid (labels cached per range).
      const nextXKey = `${x0}:${x1}:${plot.w}`
      if (nextXKey !== xKey) {
        xKey = nextXKey
        xTicks = logTicks(Math.pow(10, x0), Math.pow(10, x1), Math.max(2, Math.floor(plot.w / 44)))
        xLabels = xTicks.map(formatHz)
      }
      const nextYKey = `${yRange.lo}:${yRange.hi}:${plot.h}`
      if (nextYKey !== yKey) {
        yKey = nextYKey
        // Half decades when there is room, else whole decades (or several).
        const raw = (yRange.hi - yRange.lo) / Math.max(1, Math.floor(plot.h / 22))
        const step = raw <= 0.5 ? 0.5 : Math.ceil(raw)
        yTicks = []
        for (let y = Math.ceil(yRange.lo / step) * step; y <= yRange.hi + 1e-9; y += step) yTicks.push(y)
        yLabels = yTicks.map(powerOfTen)
      }
      g.strokeStyle = theme.grid
      g.lineWidth = 1
      g.globalAlpha = 0.5
      g.beginPath()
      for (let i = 0; i < xTicks.length; ++i) {
        const x = Math.round(px(Math.log10(xTicks[i]), x0, x1)) + 0.5
        g.moveTo(x, plot.y)
        g.lineTo(x, plot.y + plot.h)
      }
      for (let i = 0; i < yTicks.length; ++i) {
        const y = Math.round(py(yTicks[i])) + 0.5
        g.moveTo(plot.x, y)
        g.lineTo(plot.x + plot.w, y)
      }
      g.stroke()
      g.globalAlpha = 1
      g.strokeRect(plot.x - 0.5, plot.y - 0.5, plot.w + 1, plot.h + 1)
      g.fillStyle = theme.textMuted
      g.textAlign = "center"
      g.textBaseline = "top"
      for (let i = 0; i < xTicks.length; ++i) g.fillText(xLabels[i], px(Math.log10(xTicks[i]), x0, x1), plot.y + plot.h + 4)
      g.textAlign = "right"
      g.textBaseline = "middle"
      for (let i = 0; i < yTicks.length; ++i) g.fillText(yLabels[i], plot.x - 5, py(yTicks[i]))
      g.textAlign = "left"
      g.textBaseline = "alphabetic"
      g.fillText("Hz", plot.x + plot.w - 12, height - 4)

      g.save()
      g.beginPath()
      g.rect(plot.x, plot.y, plot.w, plot.h)
      g.clip()

      // References: 1/f and 1/f^2 through the center.
      g.strokeStyle = theme.textMuted
      g.globalAlpha = 0.7
      g.setLineDash(DASH)
      g.beginPath()
      slopeLine(-1, x0, x1)
      slopeLine(-2, x0, x1)
      g.stroke()
      g.setLineDash(SOLID)
      g.globalAlpha = 1

      // Spectrum: line and points.
      g.strokeStyle = theme.accent
      g.lineWidth = 1.5
      g.lineJoin = "round"
      g.beginPath()
      for (let i = 0; i < count; ++i) {
        const x = px(xs[i], x0, x1)
        const y = py(ys[i])
        if (i === 0) g.moveTo(x, y)
        else g.lineTo(x, y)
      }
      g.stroke()
      g.fillStyle = theme.accent
      g.beginPath()
      for (let i = 0; i < count; ++i) {
        const x = px(xs[i], x0, x1)
        const y = py(ys[i])
        g.moveTo(x + 1.75, y)
        g.arc(x, y, 1.75, 0, 2 * Math.PI)
      }
      g.fill()

      // Fit: slope -beta through the center (only once beta is known).
      const hasFit = isFinite(beta)
      if (hasFit) {
        g.strokeStyle = theme.series[1] || theme.text
        g.lineWidth = 2
        g.beginPath()
        slopeLine(-beta, x0, x1)
        g.stroke()
      }
      g.fillStyle = theme.textMuted
      g.textAlign = "right"
      slopeLabel("1/f", -1, x0, x1)
      slopeLabel("1/f²", -2, x0, x1)
      g.restore()

      // beta caption (top right).
      const key = hasFit ? Math.round(beta * 100) : NaN
      if (!(key === betaKey)) {
        betaKey = key
        betaLabel = hasFit ? `β = ${(key / 100).toFixed(2)}` : "β —"
      }
      g.font = smallFont
      g.textAlign = "right"
      g.textBaseline = "alphabetic"
      g.fillStyle = hasFit ? theme.series[1] || theme.text : theme.textMuted
      g.fillText(betaLabel, plot.x + plot.w, plot.y - 7)
      g.textAlign = "left"
      g.fillStyle = theme.textMuted
      g.font = font
      g.fillText("log power", plot.x, plot.y - 7)
    }

    const offFreqs = ctx.onValues("freqs", values => store(values[0], "freqs"))
    const offPsd = ctx.onValues("psd", values => store(values[0], "psd"))
    const offBeta = ctx.onValues("beta", values => {
      const v = values[0]
      if (!v || !v.array || v.array.length === 0 || typeof v.array[0] !== "number") return
      beta = v.array[v.array.length - 1]
      ctx.requestFrame(draw)
    })

    applyTheme()
    setSize(ctx.size.width, ctx.size.height)
    ctx.requestFrame(draw)

    return {
      resize(w, h) {
        setSize(w, h)
        ctx.requestFrame(draw)
      },
      themeChanged(next) {
        theme = next
        applyTheme()
        ctx.requestFrame(draw)
      },
      destroy() {
        offFreqs()
        offPsd()
        offBeta()
        canvas.remove()
      },
    }
  },
}
