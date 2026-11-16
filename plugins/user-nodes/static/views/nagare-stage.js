// nagare-stage: the Nagare demo's stage visual (nonoha view SDK 1).
//
// Plain ES module without imports: the engine serves it as a static file and
// the browser imports it directly. Helpers are top-level functions.
//
// Inputs (last batch row of each value is shown)
//   energy   f32 [R x C]      motion energy per cell: cells glow with it
//   onsets   bool [R x C]     true when a cell just fired: starts a ripple
//   vectors  f32 [R x C x 2]  mean flow (dx, dy) per cell: drifting streaks
//   count    i32, optional    object count caption
//   scene    str, optional    scene name caption
//
// Inputs arrive at ~15 Hz; the view eases between them on animation frames
// and keeps requesting frames only while something still moves. Ripples use
// a fixed pool; particles are preallocated typed arrays.
//
// With backdrop off the canvas stays transparent, to lay the stage over the
// picture it was measured on; ripples and streaks then get a dark edge so they
// stay visible on bright areas (water, sky).

const MAX_RIPPLES = 48
const ALPHA_LEVELS = 4
const EASE_SECONDS = 0.15
const STREAK_SECONDS = 0.12
const EDGE = "#000000" // under-stroke of ripples and streaks over a video

/** "#rgb[a]", "#rrggbb[aa]", "rgb[a](...)" -> [r, g, b, a] (0-255), or null. */
function parseColor(css) {
  const s = String(css).trim().toLowerCase()
  if (s[0] === "#") {
    const h = s.slice(1)
    if (!/^[0-9a-f]+$/.test(h)) return null
    const short = h.length === 3 || h.length === 4
    if (!short && h.length !== 6 && h.length !== 8) return null
    const at = i => (short ? parseInt(h[i] + h[i], 16) : parseInt(h.slice(2 * i, 2 * i + 2), 16))
    return [at(0), at(1), at(2), h.length === 4 || h.length === 8 ? at(3) : 255]
  }
  const m = /^rgba?\(([^)]*)\)$/.exec(s)
  if (!m) return null
  const p = m[1].split(/[\s,/]+/).filter(Boolean)
  if (p.length < 3) return null
  const ch = (t, scale) => (t.endsWith("%") ? (parseFloat(t) / 100) * scale : parseFloat(t))
  const c = [ch(p[0], 255), ch(p[1], 255), ch(p[2], 255), p.length > 3 ? ch(p[3], 1) * 255 : 255]
  return c.every(isFinite) ? c.map(v => Math.max(0, Math.min(255, Math.round(v)))) : null
}

let probe = null
/** Any CSS color -> [r, g, b, a], via the browser when parseColor does not know it. */
function resolveColor(css) {
  const parsed = parseColor(css)
  if (parsed) return parsed
  if (!probe) probe = document.createElement("canvas").getContext("2d", { willReadFrequently: true })
  probe.clearRect(0, 0, 1, 1)
  probe.fillStyle = "#808080"
  probe.fillStyle = css
  probe.fillRect(0, 0, 1, 1)
  const d = probe.getImageData(0, 0, 1, 1).data
  return [d[0], d[1], d[2], d[3]]
}

function rgba(c, alpha) {
  return `rgba(${c[0]},${c[1]},${c[2]},${alpha.toFixed(3)})`
}

/**
 * Bilinear sample of a rows x cols x 2 field at normalized (u, v) in [0, 1]
 * (cell centers at (c + 0.5) / cols) -> out[0], out[1].
 */
function sampleField(field, rows, cols, u, v, out) {
  let gx = u * cols - 0.5
  let gy = v * rows - 0.5
  gx = gx < 0 ? 0 : gx > cols - 1 ? cols - 1 : gx
  gy = gy < 0 ? 0 : gy > rows - 1 ? rows - 1 : gy
  const c0 = Math.floor(gx)
  const r0 = Math.floor(gy)
  const c1 = c0 + 1 < cols ? c0 + 1 : c0
  const r1 = r0 + 1 < rows ? r0 + 1 : r0
  const fx = gx - c0
  const fy = gy - r0
  const i00 = (r0 * cols + c0) * 2
  const i01 = (r0 * cols + c1) * 2
  const i10 = (r1 * cols + c0) * 2
  const i11 = (r1 * cols + c1) * 2
  for (let k = 0; k < 2; ++k) {
    const top = field[i00 + k] + (field[i01 + k] - field[i00 + k]) * fx
    const bottom = field[i10 + k] + (field[i11 + k] - field[i10 + k]) * fx
    out[k] = top + (bottom - top) * fy
  }
  return out
}

/** Free ripple slot (age >= life), else the one closest to its end. */
function rippleSlot(age, life) {
  let best = 0
  let bestProgress = -1
  for (let i = 0; i < age.length; ++i) {
    if (age[i] >= life[i]) return i
    const progress = age[i] / life[i]
    if (progress > bestProgress) {
      bestProgress = progress
      best = i
    }
  }
  return best
}

/** Move `shown` toward `target` by `ease` (0-1); true while any value is still visibly apart. */
function easeToward(shown, target, ease, epsilon) {
  let moving = false
  for (let i = 0; i < shown.length; ++i) {
    const d = target[i] - shown[i]
    if (d > epsilon || d < -epsilon) {
      shown[i] += d * ease
      moving = true
    } else {
      shown[i] = target[i]
    }
  }
  return moving
}

function readNumber(settings, key, fallback, min, max) {
  const v = typeof settings[key] === "number" ? settings[key] : parseFloat(settings[key])
  return isFinite(v) ? Math.min(max, Math.max(min, v)) : fallback
}

const now = () => performance.now()

export default {
  sdk: 1,
  id: "nagare-stage",
  title: "Nagare stage",
  description: "Calm generative stage: cells glow with motion energy, onsets ripple, flow drifts as soft streaks.",
  inputs: [
    { name: "energy", accepts: ["f32[?x?]"], description: "Motion energy per grid cell" },
    { name: "onsets", accepts: ["bool[?x?]"], description: "True for cells that just fired (starts a ripple)" },
    { name: "vectors", accepts: ["f32[?x?x2]"], description: "Mean flow (dx, dy) per grid cell" },
    { name: "count", accepts: ["i32", "f32"], optional: true, description: "Object count caption" },
    { name: "scene", accepts: ["str"], optional: true, description: "Scene name caption" },
  ],
  settings: {
    energyMax: { type: "number", default: 0, description: "Energy shown at full glow; 0 = auto (slowly decaying peak)" },
    particles: { type: "number", default: 220, description: "Number of flow streak particles" },
    glow: { type: "number", default: 1, description: "Glow intensity" },
    pixelRatio: {
      type: "number",
      default: 1,
      description:
        "Canvas pixels per CSS pixel, at most the screen's. Soft glows look the same at 1; " +
        "1.5 or 2 draw 2.25 or 4 times the pixels",
    },
    backdrop: {
      type: "boolean",
      default: true,
      description: "Paint the background; off leaves it transparent, to lay the stage over a video",
    },
    captions: { type: "boolean", default: true, description: "Show the scene and object count" },
  },
  size: { width: 480, height: 300 },
  mount(el, ctx) {
    const canvas = document.createElement("canvas")
    canvas.style.display = "block"
    el.appendChild(canvas)
    const g = canvas.getContext("2d")
    const sprite = document.createElement("canvas") // soft glow disc in the accent color
    sprite.width = 128
    sprite.height = 128
    const sg = sprite.getContext("2d")

    let width = 0
    let height = 0
    let dpr = 1
    let maxPixelRatio = 1
    const pixelRatio = () => Math.min(window.devicePixelRatio || 1, maxPixelRatio)
    let theme = ctx.theme
    let energyMax = 0
    let glow = 1
    let backdrop = true
    let captions = true

    // Energy grid (target from input, shown eased).
    let rows = 0
    let cols = 0
    let energyTarget = new Float32Array(0)
    let energyShown = new Float32Array(0)
    let energyRef = 1e-3
    // Flow grid.
    let vRows = 0
    let vCols = 0
    let vecTarget = new Float32Array(0)
    let vecShown = new Float32Array(0)
    let vecRef = 0.05
    // Onset grid size (for ripple positions).
    // Ripples (fixed pool).
    const rx = new Float32Array(MAX_RIPPLES)
    const ry = new Float32Array(MAX_RIPPLES)
    const rAge = new Float32Array(MAX_RIPPLES).fill(1)
    const rLife = new Float32Array(MAX_RIPPLES).fill(1)
    const rStrength = new Float32Array(MAX_RIPPLES)
    const rColor = new Uint8Array(MAX_RIPPLES)
    // Particles.
    let particleCount = 0
    let px = new Float32Array(0)
    let py = new Float32Array(0)
    let pAge = new Float32Array(0)
    let pLife = new Float32Array(0)
    let pvx = new Float32Array(0) // stage px/s, from the last update
    let pvy = new Float32Array(0)
    let pLevel = new Uint8Array(0) // alpha level, ALPHA_LEVELS = hidden
    const sample = new Float32Array(2)

    let count = NaN
    let countLabel = ""
    let sceneLabel = ""
    let vignette = null
    let rippleColors = []
    let captionFont = ""
    let animating = false
    let last = now()

    function applyTheme() {
      const accent = resolveColor(theme.accent)
      const gradient = sg.createRadialGradient(64, 64, 0, 64, 64, 64)
      gradient.addColorStop(0, rgba(accent, 1))
      gradient.addColorStop(0.3, rgba(accent, 0.4))
      gradient.addColorStop(0.65, rgba(accent, 0.1))
      gradient.addColorStop(1, rgba(accent, 0))
      sg.clearRect(0, 0, 128, 128)
      sg.fillStyle = gradient
      sg.fillRect(0, 0, 128, 128)
      rippleColors = [theme.accent, theme.series[6] || theme.accent, theme.series[4] || theme.accent]
      captionFont = `500 11px ${theme.fontFamily}`
      vignette = null
    }

    function setParticles(n) {
      particleCount = n
      px = new Float32Array(n)
      py = new Float32Array(n)
      pAge = new Float32Array(n)
      pLife = new Float32Array(n)
      pvx = new Float32Array(n)
      pvy = new Float32Array(n)
      pLevel = new Uint8Array(n)
      for (let i = 0; i < n; ++i) respawn(i, Math.random())
    }

    function respawn(i, ageFraction) {
      px[i] = Math.random()
      py[i] = Math.random()
      pLife[i] = 2 + 3 * Math.random()
      pAge[i] = pLife[i] * ageFraction
    }

    function readSettings(s) {
      energyMax = readNumber(s, "energyMax", 0, 0, 1e9)
      glow = readNumber(s, "glow", 1, 0, 4)
      backdrop = s.backdrop !== false
      captions = s.captions !== false
      const n = Math.round(readNumber(s, "particles", 220, 0, 3000))
      if (n !== particleCount) setParticles(n)
      const ratio = readNumber(s, "pixelRatio", 1, 0.25, 4)
      if (ratio !== maxPixelRatio) {
        maxPixelRatio = ratio
        if (width > 0) setSize(width, height)
      }
    }

    function setSize(w, h) {
      width = Math.max(0, w)
      height = Math.max(0, h)
      dpr = pixelRatio()
      canvas.style.width = `${width}px`
      canvas.style.height = `${height}px`
      canvas.width = Math.max(1, Math.round(width * dpr))
      canvas.height = Math.max(1, Math.round(height * dpr))
      vignette = null
    }

    function draw() {
      const t = now()
      const dt = Math.min(0.05, Math.max(0, (t - last) / 1000))
      last = t
      if (pixelRatio() !== dpr) setSize(width, height)
      g.setTransform(canvas.width / Math.max(1, width), 0, 0, canvas.height / Math.max(1, height), 0, 0)
      const ease = 1 - Math.exp(-dt / EASE_SECONDS)
      const eRef = energyMax > 0 ? energyMax : energyRef
      let moving = easeToward(energyShown, energyTarget, ease, eRef * 1e-3)
      if (easeToward(vecShown, vecTarget, ease, vecRef * 1e-3)) moving = true

      // Background with a soft center light, or nothing over a video.
      g.globalCompositeOperation = "source-over"
      g.globalAlpha = 1
      if (backdrop) {
        g.fillStyle = theme.background
        g.fillRect(0, 0, width, height)
        if (!vignette) {
          vignette = g.createRadialGradient(width / 2, height / 2, 0, width / 2, height / 2, Math.max(width, height) * 0.7)
          vignette.addColorStop(0, theme.surface)
          vignette.addColorStop(1, theme.background)
        }
        g.fillStyle = vignette
        g.fillRect(0, 0, width, height)
      } else {
        g.clearRect(0, 0, width, height)
      }

      const additive = theme.isDark ? "lighter" : "source-over"
      const cellMin = rows > 0 ? Math.min(width / cols, height / rows) : Math.min(width, height) / 6

      // Glowing cells.
      if (rows > 0) {
        g.globalCompositeOperation = additive
        const cw = width / cols
        const ch = height / rows
        const strength = (theme.isDark ? 0.55 : 0.35) * glow
        for (let r = 0; r < rows; ++r) {
          for (let c = 0; c < cols; ++c) {
            let e = energyShown[r * cols + c] / eRef
            if (!(e > 0.01)) continue
            if (e > 1.5) e = 1.5
            const size = cellMin * (0.7 + 1.3 * Math.sqrt(e))
            g.globalAlpha = Math.min(1, e * strength)
            g.drawImage(sprite, (c + 0.5) * cw - size / 2, (r + 0.5) * ch - size / 2, size, size)
          }
        }
      }

      // Flow streaks: particles drift with the (bilinear) flow field.
      if (vRows > 0 && particleCount > 0) {
        const speedScale = (0.3 * Math.min(width, height)) / vecRef // stage px/s per flow unit
        for (let i = 0; i < particleCount; ++i) {
          sampleField(vecShown, vRows, vCols, px[i], py[i], sample)
          const vx = sample[0] * speedScale
          const vy = sample[1] * speedScale
          const s = Math.hypot(sample[0], sample[1]) / vecRef
          if (s > 0.02) moving = true
          px[i] += (vx * dt) / Math.max(1, width)
          py[i] += (vy * dt) / Math.max(1, height)
          pAge[i] += dt * (0.3 + Math.min(1, s))
          if (pAge[i] >= pLife[i] || px[i] < 0 || px[i] > 1 || py[i] < 0 || py[i] > 1) respawn(i, 0)
          const life = pAge[i] / pLife[i]
          const alpha = Math.sin(Math.PI * life) * Math.min(1, s * 1.5)
          pvx[i] = vx
          pvy[i] = vy
          pLevel[i] = alpha < 0.05 ? ALPHA_LEVELS : Math.min(ALPHA_LEVELS - 1, Math.floor(alpha * ALPHA_LEVELS))
        }
        g.lineCap = "round"
        for (let level = 0; level < ALPHA_LEVELS; ++level) {
          g.beginPath()
          let any = false
          for (let i = 0; i < particleCount; ++i) {
            if (pLevel[i] !== level) continue
            const x = px[i] * width
            const y = py[i] * height
            g.moveTo(x, y)
            g.lineTo(x - pvx[i] * STREAK_SECONDS, y - pvy[i] * STREAK_SECONDS)
            any = true
          }
          if (!any) continue
          // Over a picture the streaks compete with its texture: brighter, wider, edged.
          const alpha = Math.min(1, ((level + 1) / ALPHA_LEVELS) * (theme.isDark ? 0.45 : 0.35) * (backdrop ? 1 : 1.8))
          if (!backdrop) {
            g.globalCompositeOperation = "source-over"
            g.strokeStyle = EDGE
            g.lineWidth = 4
            g.globalAlpha = alpha * 0.5
            g.stroke()
          }
          g.globalCompositeOperation = additive
          g.strokeStyle = theme.text
          g.lineWidth = backdrop ? 1.5 : 2
          g.globalAlpha = alpha
          g.stroke()
        }
      }

      // Ripples.
      g.globalCompositeOperation = additive
      for (let i = 0; i < MAX_RIPPLES; ++i) {
        if (rAge[i] >= rLife[i]) continue
        rAge[i] += dt
        const p = rAge[i] / rLife[i]
        if (p >= 1) continue
        moving = true
        const out = 1 - (1 - p) * (1 - p) * (1 - p) // ease-out
        const fade = (1 - p) * (1 - p) * rStrength[i]
        const x = rx[i] * width
        const y = ry[i] * height
        const radius = cellMin * (0.25 + (backdrop ? 2.2 : 1.5) * out) // smaller over a picture: it stays visible
        g.beginPath()
        g.arc(x, y, radius, 0, 2 * Math.PI)
        if (!backdrop) {
          g.globalCompositeOperation = "source-over"
          g.strokeStyle = EDGE
          g.lineWidth = 3 + 2 * (1 - p)
          g.globalAlpha = fade * 0.5
          g.stroke()
          g.globalCompositeOperation = additive
        }
        g.strokeStyle = rippleColors[rColor[i]]
        g.lineWidth = 1 + 2 * (1 - p)
        g.globalAlpha = fade
        g.stroke()
        g.globalAlpha = fade * 0.45
        g.lineWidth = 1
        g.beginPath()
        g.arc(x, y, radius * 0.62, 0, 2 * Math.PI)
        g.stroke()
      }

      // Captions.
      g.globalCompositeOperation = "source-over"
      g.globalAlpha = 1
      g.font = captionFont
      g.fillStyle = theme.textMuted
      g.textBaseline = "bottom"
      if (captions && sceneLabel) {
        g.textAlign = "left"
        g.fillText(sceneLabel, 12, height - 10)
      }
      if (captions && countLabel) {
        g.textAlign = "right"
        g.fillText(countLabel, width - 12, height - 10)
      }
      if (rows === 0 && vRows === 0) {
        g.textAlign = "center"
        g.textBaseline = "middle"
        g.fillText("Waiting for energy, onsets and vectors…", width / 2, height / 2)
      }

      animating = moving
      if (moving) ctx.requestFrame(draw)
    }

    function wake() {
      if (!animating) last = now()
      ctx.requestFrame(draw)
    }

    /** Grid [B, R, C] value -> { rows, cols, offset of the last row } or null. */
    function gridOf(v, depth) {
      if (!v || !v.array || v.shape.length < 3 + (depth > 1 ? 1 : 0)) return null
      const r = v.shape[1]
      const c = v.shape[2]
      const size = r * c * depth
      const offset = (v.shape[0] - 1) * size
      if (size <= 0 || offset < 0 || v.array.length < offset + size) return null
      return { rows: r, cols: c, offset, size }
    }

    const offEnergy = ctx.onValues("energy", values => {
      const v = values[0]
      const grid = gridOf(v, 1)
      if (!grid || !(v.array instanceof Float32Array)) return
      if (grid.rows !== rows || grid.cols !== cols) {
        rows = grid.rows
        cols = grid.cols
        energyTarget = new Float32Array(grid.size)
        energyShown = new Float32Array(grid.size)
      }
      let max = 0
      for (let i = 0; i < grid.size; ++i) {
        const e = v.array[grid.offset + i]
        const x = e === e ? e : 0
        energyTarget[i] = x
        if (x > max) max = x
      }
      energyRef = Math.max(1e-3, max, energyRef * 0.995)
      wake()
    })

    const offOnsets = ctx.onValues("onsets", values => {
      const v = values[0]
      const grid = gridOf(v, 1)
      if (!grid) return
      const a = v.array
      const batch = v.shape[0]
      const eRef = energyMax > 0 ? energyMax : energyRef
      let fired = false
      for (let b = 0; b < batch; ++b) {
        const base = b * grid.size
        for (let i = 0; i < grid.size; ++i) {
          if (!a[base + i]) continue
          const r = Math.floor(i / grid.cols)
          const c = i - r * grid.cols
          const slot = rippleSlot(rAge, rLife)
          rx[slot] = (c + 0.5) / grid.cols
          ry[slot] = (r + 0.5) / grid.rows
          rAge[slot] = 0
          rLife[slot] = 2.2 + Math.random() * 1.2
          const e = grid.rows === rows && grid.cols === cols ? energyTarget[i] / eRef : 0.6
          rStrength[slot] = 0.45 + 0.55 * Math.min(1, e > 0 ? e : 0)
          rColor[slot] = (r * 7 + c * 3) % 3
          fired = true
        }
      }
      if (fired) wake()
    })

    const offVectors = ctx.onValues("vectors", values => {
      const v = values[0]
      const grid = gridOf(v, 2)
      if (!grid || v.shape[3] !== 2 || !(v.array instanceof Float32Array)) return
      if (grid.rows !== vRows || grid.cols !== vCols) {
        vRows = grid.rows
        vCols = grid.cols
        vecTarget = new Float32Array(grid.size)
        vecShown = new Float32Array(grid.size)
      }
      let max = 0
      for (let i = 0; i < grid.size; i += 2) {
        const dx = v.array[grid.offset + i]
        const dy = v.array[grid.offset + i + 1]
        const ok = dx === dx && dy === dy
        vecTarget[i] = ok ? dx : 0
        vecTarget[i + 1] = ok ? dy : 0
        const m = ok ? Math.hypot(dx, dy) : 0
        if (m > max) max = m
      }
      vecRef = Math.max(0.05, max, vecRef * 0.995)
      wake()
    })

    const offCount = ctx.onValues("count", values => {
      const v = values[0]
      if (!v || !v.array || v.array.length === 0) return
      const n = Math.round(Number(v.array[v.array.length - 1]))
      if (n === count) return
      count = n
      countLabel = isFinite(n) ? `${n} ${n === 1 ? "object" : "objects"}` : ""
      wake()
    })

    const offScene = ctx.onValues("scene", values => {
      const v = values[0]
      if (!v || !v.array || v.array.length === 0) return
      const label = String(v.array[v.array.length - 1]).toUpperCase()
      if (label === sceneLabel) return
      sceneLabel = label
      wake()
    })

    applyTheme()
    readSettings(ctx.settings)
    setSize(ctx.size.width, ctx.size.height)
    ctx.requestFrame(draw)

    return {
      resize(w, h) {
        setSize(w, h)
        wake()
      },
      settingsChanged(s) {
        readSettings(s)
        wake()
      },
      themeChanged(next) {
        theme = next
        applyTheme()
        wake()
      },
      destroy() {
        offEnergy()
        offOnsets()
        offVectors()
        offCount()
        offScene()
        canvas.remove()
      },
    }
  },
}
