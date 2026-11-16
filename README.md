# motion_synth

**ながれ (nagare)** — everyday and natural flows, played as music.

A [nonoha](https://hub.nonoha.dev/) workspace that turns the motion in a
video or a camera into music in real time. Optical flow and motion grids
drive a polyphonic synth; the scene (forest, river, crosswalk, traffic)
chooses the scale and the sound. An LLM can look at the picture now and then
and choose the scene and mood for you (optional).

## How it works

```mermaid
flowchart LR
    src["VideoFileCapture or CameraCapture"] --> gray["Resize, CvtColor<br/>(320×180)"]
    gray --> flow["OpticalFlowFarneback"] --> grid["MotionGrid"]
    gray --> blobs["BlobCounter"]
    grid --> fluct["FluctuationAnalyzer"]
    grid & blobs & fluct --> map["FlowToMusic, ScaleQuantizer"]
    preset["ScenePreset"] --> map
    map --> synth["Oscillator, PolyVoice, Noise, ModFilter,<br/>Panner, Mixer, Reverb, SoftClip"]
    synth --> out["AudioDevicePlayStream"]
    src -. "preview (JPEG)" .-> llm["LLMInterpret (optional)"]
    grid -. "motion summary" .-> llm
    llm -. "scene, mood, caption" .-> preset
```

- **`nagare_core`**: analysis and music. It uses portable nodes only (no
  devices or files), so the same graph also runs in embedded hosts.
- **`app`**: devices, files and the AI around it: video file or camera in,
  audio out, the LLM request, and the app's controls. It runs `nagare_core`
  through a GraphProxy node.
- **The app** (`/app`): start and stop, video or camera, clip choice, the
  scene, mood and caption, and the AI key.

```text
motion_synth/
├── flows/default.vnf/
│   ├── app/                    # the web app (index.html + nonoha-client)
│   └── graphs/
│       ├── nagare_core.vng/    # analysis and music (portable)
│       └── app.vng/            # devices, files, AI; data/footage/ holds your clips
├── plugins/
│   ├── user-nodes/             # this workspace's nodes and views (fluctuation, music mapping)
│   ├── cv-nodes/               # submodule: OpenCV nodes
│   ├── audio-nodes/            # submodule: synthesis and audio output
│   └── genai-nodes/            # submodule: LLM nodes
├── nonoha-engine/              # submodule: the engine (with nonoha-core and the editor)
└── tools/                      # development tools (see Development)
```

## Requirements

- Windows, macOS or Linux, with an audio output device
- Python 3.11 and [uv](https://docs.astral.sh/uv/)
- A webcam (optional)
- An API key for the AI (optional): Gemini (free tier), OpenRouter or
  Anthropic. Without a key the music keeps playing.

The workspace uses nonoha engine 1.1 (in development; included as a
submodule).

## Getting started

Clone with the submodules, into a folder named `motion_synth` (nonoha uses
the folder name as the workspace name):

```bash
git clone --recurse-submodules https://github.com/viestyle-dev/motion_synth.git motion_synth
cd motion_synth
uv sync
uv run python tools/make_test_footage.py   # a synthetic test clip (see Footage)
```

Then run it in one of these ways:

- **nonoha Hub**: add the folder as an external workspace, then start the
  engine from its page.
- **Command line**:

  ```bash
  uv run nonoha-engine/main.py --vnf flows/default.vnf --plugins ./plugins
  ```

  Open the app at <http://127.0.0.1:8000/app/> and the editor at
  <http://127.0.0.1:8000/editor/?engine-uri=127.0.0.1:8000>.

**Start** plays sound right away: turn your volume down first.

On Linux, the audio and OpenCV nodes need PortAudio and the OpenGL runtime
library (`sudo apt install libportaudio2 libgl1`).

## Footage

Stock clips are not redistributed with the workspace. Put video files in
`flows/default.vnf/graphs/app.vng/data/footage/`; the app lists them in its
clip menu. `tools/make_test_footage.py` writes a synthetic clip
(`test_sway.mp4`) with swaying, flowing and crossing motion, and the camera
works without any file.

The analysis runs at 320×180 gray with optical flow, so a steady camera
(tripod or stable drone) with gentle, continuous motion works best. Prefer
clips without identifiable people: with the AI on, preview frames are sent to
the LLM provider (free tiers may use inputs for training).

Clips that work well:

| Scene | Clip | Notes |
| --- | --- | --- |
| forest | [Tall trees swaying in the wind](https://www.pexels.com/video/tall-trees-swaying-in-the-wind-8573570/) (Pexels, 4K, 36 s) | Low angle, gentle sway |
| forest | [Swaying leaves of the trees in the forest](https://www.pexels.com/video/swaying-leaves-of-the-trees-in-the-forest-6937083/) (Pexels, 4K, 10 s) | Loops well, canopy |
| river | [Flowing river, river stream](https://pixabay.com/videos/flowing-river-river-river-stream-317508/) (Pixabay, 4K) | Continuous flow |
| river | [Flowing water over rocks](https://pixabay.com/videos/flowing-water-river-stream-323177/) (Pixabay, 2880×2160) | Clear water, rocks |
| crosswalk | [Aerial view of urban pedestrian crossing](https://www.pexels.com/video/aerial-view-of-urban-pedestrian-crossing-30935166/) (Pexels, 4K, 17 s) | Top-down: no identifiable faces |
| traffic | [Aerial view of city traffic at night](https://mixkit.co/free-stock-video/aerial-view-of-city-traffic-at-night-11/) (Mixkit, 1080p, 13 s) | Avenues and bridges |
| traffic | [City traffic at night](https://mixkit.co/free-stock-video/city-traffic-at-night-1151/) (Mixkit, 1080p, 27 s) | Aerial, city lights |

Each clip is under its site's license:
[Pexels License](https://www.pexels.com/license/),
[Pixabay Content License](https://pixabay.com/service/license-summary/),
[Mixkit Stock Video Free License](https://mixkit.co/license/#videoFree)
(some Mixkit clips are under a restricted license; check each page).

## AI (optional)

With the AI on, `LLMInterpret` sends the latest preview frame and the motion
measurements to the provider, at most every 20 seconds and 100 times a day,
and the reply sets the scene, mood and caption. Enter the key in the app's
**AI key** dialog (or in the editor's Environment settings, the nonoha Hub's
workspace page, or the workspace's `.env` file). The key is an environment
value: it stays on this machine and is never stored in the graph. See
[genai-nodes](https://github.com/viestyle-dev/genai-nodes) for providers,
costs and limits.

## Development

```bash
uv run --with pytest pytest plugins/user-nodes/tests   # this workspace's nodes
cd tools/portability && uv run pytest -q              # nagare_core on the embedded runtime's Python (3.13)
```

- `tools/layout/`: generates the graphs and their editor layouts. Run it
  with the engine stopped; it overwrites `graph.json` and `settings.json`.
- `tools/portability/`: runs `nagare_core` with nonoha-core and portable
  nodes only, as an embedded host would.
- `tools/dev/`: tools for nonoha development: `feed_frames.ts` feeds
  synthetic frames into a running engine; `gen_view_manifests.mjs`
  regenerates the plugins' view manifests after a view changes.

## Contributing

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
Pull requests require signing the [nonoha CLA](CLA.md) (a one-time
comment on your first PR, shared across the nonoha repositories).

## Security

See [SECURITY.md](SECURITY.md) for how to report vulnerabilities.

## License

Apache License 2.0 — see [LICENSE](LICENSE) and [NOTICE](NOTICE). The
submodules have their own licenses: nonoha-engine is AGPL-3.0 (or a
commercial license), and cv-nodes, audio-nodes and genai-nodes are
Apache-2.0.
