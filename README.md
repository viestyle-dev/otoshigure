# おとしぐれ (otoshigure)

English | [日本語](README.ja.md)

**The sway of the flow, played as sound.**

Trees swaying in the wind, the water of a river, people passing by.
There are flows everywhere, and every flow sways.

Otoshigure plays sound from that sway.
From the scene comes the sound, and the sound brings the scene back to mind.

## About this workspace

A [nonoha](https://hub.nonoha.dev/) workspace that reads the motion in a
video or a camera and plays it in real time. Optical flow and motion grids
drive a polyphonic synth; the scene (forest, river, crosswalk, traffic)
chooses the scale and the sound. At intervals, an LLM can look at the picture
and choose the scene and mood for you (optional).

## How it works

```mermaid
flowchart LR
    src["VideoFileCapture (paced by VideoPacer)<br/>or CameraCapture"] --> gray["Resize, CvtColor<br/>(320×180)"]
    gray --> flow["OpticalFlowFarneback"] --> grid["MotionGrid"]
    gray --> blobs["BlobCounter"]
    grid --> fluct["FluctuationAnalyzer"]
    grid --> onsets["MotionOnsets"]
    grid & blobs & fluct --> map["FlowToMusic"]
    onsets --> quant["ScaleQuantizer"]
    map -- "chord, density" --> quant
    preset["ScenePreset"] --> map & quant
    map & quant --> synth["Oscillator, PolyVoice, Noise, ModFilter,<br/>Panner, Mixer, Reverb, SoftClip"]
    synth --> out["AudioDevicePlayStream"]
    src -. "preview (JPEG)" .-> llm["LLMInterpret (optional)"]
    grid -. "motion summary" .-> llm
    llm -. "scene, mood, caption" .-> preset
```

How the music follows the picture:

- **Its own scale of motion.** Motion is measured in pixels per frame, which
  differs a hundredfold between a canopy in a breeze and a waterfall.
  FlowToMusic scales it by a reference that follows the scene's own motion,
  and MotionOnsets fires on each cell's rise above its own recent level, so
  calm and busy footage both play their whole range.
- **Layers.** Motion energy sets the pad's level and brightness and the
  noise (water, wind); the flow direction pans the noise; moving objects
  (BlobCounter) set how many notes play; onsets play notes on the scene's
  scale, higher rows higher, panned by column.
- **Harmony.** The pad plays chords of the scene's scale and moves to another
  one now and then, when the 1/f fluctuation turns or the motion surges; the
  notes lean to the chord's tones.
- **Runs.** A cell whose motion has a clear direction (a car, a crowd
  crossing) adds a short run through the chord, up or down with the motion
  and panned along it.
- **The app** lays the stage over the picture: cells glow where things move,
  streaks follow the flow, and each note starts a ripple where it came from.
  **Picture** turns the picture off.

- **`otoshigure_core`**: analysis and music. It uses portable nodes only (no
  devices or files), so the same graph also runs in embedded hosts.
- **`app`**: devices, files and the AI around it: video file or camera in,
  audio out, the LLM request, and the app's controls. It runs `otoshigure_core`
  through a GraphProxy node.
- **The app** (`/app`): start and stop, video or camera, clip choice, the
  picture under the stage, the scene, mood and caption, and the AI key.

```text
otoshigure/
├── flows/default.vnf/
│   ├── app/                    # the web app (index.html + nonoha-client)
│   └── graphs/
│       ├── otoshigure_core.vng/    # analysis and music (portable)
│       └── app.vng/            # devices, files, AI; data/footage/ holds the clips (local/: not published)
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

Clone with the submodules, into a folder named `otoshigure` (nonoha uses
the folder name as the workspace name):

```bash
git clone --recurse-submodules https://github.com/viestyle-dev/otoshigure.git otoshigure
cd otoshigure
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

Clips go in `flows/default.vnf/graphs/app.vng/data/footage/`; the app lists
them in its clip menu. The workspace on nonoha Hub comes with sample clips
there (see below), and the app opens with the river. A git clone does not
include them (videos are not kept in git): download them from the links into
that folder. `tools/make_test_footage.py` writes a synthetic clip
(`test_sway.mp4`) with swaying, flowing and crossing motion, and the camera
works without any file.

The analysis runs at 320×180 gray with optical flow, so a steady camera
(tripod or stable drone) with gentle, continuous motion works best. Prefer
clips without identifiable people: with the AI on, preview frames are sent to
the LLM provider (free tiers may use inputs for training).

Clips play at their own speed: on a 15 Hz clock, a 30 fps clip reads two
frames per tick, and `ValuesGetLast` passes on only the newest (the preview
and the analysis handle one frame per tick). Every frame is decoded, scaled
to 640×360 as it is read (see cv-nodes' VideoFileCapture readers):

- Windows (Media Foundation) and macOS (AVFoundation) decode and scale on
  the GPU, so a 4K clip costs about what a small one does.
- Linux and Raspberry Pi read with the `ffmpeg` command when it is installed
  (`sudo apt install ffmpeg`), on the hardware decoder where there is one:
  HEVC on a Raspberry Pi 5 (H.264 is decoded on the CPU there), H.264 up to
  1080p30 on a Raspberry Pi Zero 2 W or 4. Without `ffmpeg`, OpenCV's FFmpeg
  converts every full frame on the CPU (about one core for 4K at 24–30 fps).

Sample clips (bundled on nonoha Hub; 720p, from Mixkit unless noted):

| Scene | Clip | Notes |
| --- | --- | --- |
| forest | [Autumn maple leaves being moved by the wind](https://mixkit.co/free-stock-video/autumn-maple-leaves-being-moved-by-the-wind-1611/) (51 s) | Looking up, leaves swaying |
| forest | [Sunlight through the branches being moved by the wind](https://mixkit.co/free-stock-video/sunlight-through-the-branches-being-moved-by-the-wind-3969/) (16 s) | Branches swaying against the light |
| forest | [Gloomy forest full of trees during a rainy afternoon](https://mixkit.co/free-stock-video/gloomy-forest-full-of-trees-during-a-rainy-afternoon-22729/) (8 s) | Quiet: trunks in the rain, little motion; stabilized and edited to loop |
| forest | [The wind gently moves the forest's lush vegetation on a foggy day](https://mixkit.co/free-stock-video/the-wind-gently-moves-the-forests-lush-vegetation-on-a-50870/) (14 s) | Quiet: a foggy forest, leaves barely moving; edited to loop |
| river | [Small river in the forest](https://mixkit.co/free-stock-video/small-river-in-the-forest-4374/) (21 s) | Continuous flow; the app opens with it |
| crosswalk | [Crowds of people cross a street junction](https://mixkit.co/free-stock-video/crowds-of-people-cross-a-street-junction-4401/) (20 s) | Time-lapse from above; people are small |
| crosswalk | [Shibuya Crossing, Tokyo, Japan](https://commons.wikimedia.org/wiki/File:Shibuya_Crossing,_Tokyo,_Japan_(video).webm) by Basile Morin (Wikimedia Commons, CC BY-SA 4.0; 19 s) | Real time, from above; only its wide shots, joined |
| traffic | [Aerial view of city traffic at night](https://mixkit.co/free-stock-video/aerial-view-of-city-traffic-at-night-11/) (13 s) | Avenues and bridges |
| traffic | [City traffic at night](https://mixkit.co/free-stock-video/city-traffic-at-night-1151/) (27 s) | Aerial, city lights |

Other clips that work well (not bundled; download them yourself into
`data/footage/local/`):

| Scene | Clip | Notes |
| --- | --- | --- |
| forest | [Tall trees swaying in the wind](https://www.pexels.com/video/tall-trees-swaying-in-the-wind-8573570/) (Pexels, 4K, 36 s) | Low angle, gentle sway |
| forest | [Swaying leaves of the trees in the forest](https://www.pexels.com/video/swaying-leaves-of-the-trees-in-the-forest-6937083/) (Pexels, 4K, 10 s) | Loops well, canopy |
| river | [Flowing river, river stream](https://pixabay.com/videos/flowing-river-river-river-stream-317508/) (Pixabay, 4K) | Continuous flow |
| river | [Flowing water over rocks](https://pixabay.com/videos/flowing-water-river-stream-323177/) (Pixabay, 2880×2160) | Clear water, rocks |
| crosswalk | [Aerial view of urban pedestrian crossing](https://www.pexels.com/video/aerial-view-of-urban-pedestrian-crossing-30935166/) (Pexels, 4K, 17 s) | Top-down: no identifiable faces |

Each clip is under its site's license:
[Mixkit Stock Video Free License](https://mixkit.co/license/#videoFree),
[Pexels License](https://www.pexels.com/license/),
[Pixabay Content License](https://pixabay.com/service/license-summary/).
The Mixkit samples are under its Free License, which allows redistributing
them, and the Shibuya clip is under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) (credit and
changes in [NOTICE](NOTICE)); other Mixkit clips may be under its Restricted License (personal use
only), so check each page. Pexels and Pixabay clips may not be redistributed
as files: put them (and any clip you may not share) in `data/footage/local/`.
The app lists that folder's clips too, and the published workspace leaves the
folder out (`[tool.nonoha-hub.publish].exclude` in pyproject.toml).

The workspace's thumbnail and gallery (`media/`) show the app playing the
sample clips.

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
cd tools/portability && uv run pytest -q              # otoshigure_core on the embedded runtime's Python (3.13)
```

- `tools/layout/`: writes the graphs' editor layouts (`settings.json`) from
  `graph.json` and `node_shapes.json` (each node's ports), on the editor's
  grid. Run it with the engine stopped; it replaces the layout arranged in
  the editor.
- `tools/portability/`: runs `otoshigure_core` with nonoha-core and portable
  nodes only, as an embedded host would.
- `tools/dev/`: tools for nonoha development: `feed_frames.ts` feeds
  synthetic frames into a running engine; `measure_reader.py <clip>` shows
  which video readers work on this machine, whether they decode in hardware
  and the CPU per frame; `measure_core.py [clip]` shows the CPU `otoshigure_core`
  needs per second of play (for checking a Mac or a Raspberry Pi).
- View manifests (`<package>/static/views/manifest.json`, inside each
  plugin's Python package) are generated from the view
  modules with nonoha-editor's `packages/nonoha-views/bin/view-manifest.mjs`
  (see [CONTRIBUTING.md](CONTRIBUTING.md)).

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
Apache-2.0. The sample clips in `data/footage/` have their own licenses: the Mixkit Stock
Video Free License (`mixkit-*.mp4`) and CC BY-SA 4.0 (`commons-*.mp4`); see
[NOTICE](NOTICE).
