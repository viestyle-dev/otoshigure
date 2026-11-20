// Feeds moving synthetic gray frames into otoshigure_core at 15 fps (no audio).
// Run from a nonoha-client-js checkout (https://github.com/viestyle-dev/nonoha-client-js):
//   npx esbuild <this file> --bundle --platform=node --format=esm --alias:nonoha-client-js=./src/index.ts --outfile=feed.mjs
//   node feed.mjs [seconds]      (engine address: NONOHA_ENGINE, default 127.0.0.1:8765)
import { GraphClient, PortDataType } from 'nonoha-client-js'

const GATEWAY = process.env.NONOHA_ENGINE ?? '127.0.0.1:8765'
const W = 320, H = 180
const seconds = Number(process.argv[2] ?? 600)

function texture(shift: number, out: Uint8Array) {
  for (let y = 0; y < H; y++) {
    const sway = 6 * Math.sin(shift * 0.05 + y * 0.03)
    for (let x = 0; x < W; x++) {
      const u = x + shift * 2 + sway
      out[y * W + x] = 128 + 60 * Math.sin(u * 0.21) * Math.cos(y * 0.17) + 40 * Math.sin((u + y) * 0.05)
    }
  }
}

const graph = new GraphClient(GATEWAY, 'otoshigure_core')
graph.connect()
const frame = new Uint8Array(W * H)
let i = 0
const timer = setInterval(() => {
  texture(i++, frame)
  graph.dispatchInput({ portName: 'frame', values: [{ dataType: PortDataType.Uint8, shape: [1, H, W], array: frame }] })
}, 66)
setTimeout(() => {
  clearInterval(timer)
  graph.close()
  process.exit(0)
}, seconds * 1000)
