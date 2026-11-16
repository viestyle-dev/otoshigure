// Generate / verify view manifests from the view modules' metadata.
// Run after editing a view: node tools/dev/gen_view_manifests.mjs
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..') // the workspace
const plugins = {
  'cv-nodes': { dir: `${root}/plugins/cv-nodes/static/views`, views: { 'flow-overlay.js': [{ node: 'MotionGrid', port: 'vectors' }, { node: 'OpticalFlowFarneback', port: 'flow' }] }, write: false },
  'user-nodes': { dir: `${root}/plugins/user-nodes/static/views`, views: { 'fluctuation-loglog.js': [{ node: 'FluctuationAnalyzer', port: 'psd' }], 'nagare-stage.js': [{ node: 'MotionGrid', port: 'energy' }] }, write: true },
  template: { dir: `${root}/nonoha-engine/templates/default/plugins/user-nodes/static/views`, views: { 'spectrum-bars.js': [{ node: 'SpectrumAnalyzer', port: 'spectrum' }] }, write: true },
}
// Views are plain .js modules: import temporary .mjs copies to read their metadata.
const scratch = fs.mkdtempSync(path.join(os.tmpdir(), 'nonoha-views-'))
let failed = false
for (const [name, p] of Object.entries(plugins)) {
  const entries = []
  for (const [file, suits] of Object.entries(p.views)) {
    const copy = path.join(scratch, `${name}-${file.replace('.js', '.mjs')}`)
    fs.copyFileSync(path.join(p.dir, file), copy)
    const view = (await import(pathToFileURL(copy).href + `?t=${Date.now()}`)).default
    if (view.sdk !== 1 || typeof view.mount !== 'function') { console.error('bad view', file); failed = true }
    const { mount, sdk, ...meta } = view
    entries.push({ id: meta.id, title: meta.title, description: meta.description, module: file, inputs: meta.inputs, settings: meta.settings, size: meta.size, suits })
  }
  const manifestPath = path.join(p.dir, 'manifest.json')
  if (p.write) {
    const manifest = { sdk: 1, views: entries }
    fs.writeFileSync(manifestPath, JSON.stringify(manifest, null, 2) + '\n')
    console.log('wrote', manifestPath)
  }
  // Verify: valid JSON, ViewManifest shape, metadata equal to the modules.
  const m = JSON.parse(fs.readFileSync(manifestPath, 'utf8'))
  const problems = []
  if (m.sdk !== 1) problems.push('sdk')
  if (!Array.isArray(m.views)) problems.push('views')
  for (const v of m.views) {
    for (const k of ['id', 'module', 'inputs']) if (v[k] === undefined) problems.push(`${v.id}: ${k}`)
    if (!fs.existsSync(path.join(p.dir, v.module))) problems.push(`${v.id}: module missing`)
    for (const input of v.inputs) if (typeof input.name !== 'string' || !Array.isArray(input.accepts)) problems.push(`${v.id}: input`)
    for (const [k, s] of Object.entries(v.settings ?? {})) if (!['number', 'string', 'boolean'].includes(s.type)) problems.push(`${v.id}: setting ${k}`)
    for (const s of v.suits ?? []) if (typeof s.node !== 'string' || typeof s.port !== 'string') problems.push(`${v.id}: suit`)
    const e = entries.find(x => x.id === v.id)
    for (const k of ['title', 'description', 'inputs', 'settings', 'size']) if (JSON.stringify(e[k]) !== JSON.stringify(v[k])) problems.push(`${v.id}: ${k} differs from module`)
  }
  for (const h of m.portHints ?? []) if (typeof h.node !== 'string' || typeof h.port !== 'string' || !['rgb', 'bgr', undefined].includes(h.colorOrder)) problems.push('portHint')
  console.log(name, problems.length ? problems : 'manifest OK', m.views.map(v => v.id), (m.portHints ?? []).map(h => `${h.node}.${h.port}`))
  if (problems.length) failed = true
}
process.exit(failed ? 1 : 0)
