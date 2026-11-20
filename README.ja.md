# おとしぐれ (otoshigure)

[English](README.md) | 日本語

**流れの揺らぎが、音を奏でる。**

風にゆれる木々、川の水、行き交う人。
どこにも流れがあり、流れには揺らぎがある。

おとしぐれは、その揺らぎから音を奏でる。
情景から音がうまれ、音から情景が思い起こされる。

## このワークスペースについて

映像やカメラの動きを読み取り、その場で音にする [nonoha](https://hub.nonoha.dev/) のワークスペースです。
オプティカルフローと動きのマス目が、和音を鳴らせるシンセを動かします。音階と音色は、場面（森、川、横断歩道、車の流れ）で決まります。
定期的に、LLMに画面を見せて、場面と雰囲気を選ばせることもできます（任意）。

## 仕組み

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

音が映像に沿う仕組み:

- **景色ごとの動きの基準**: 動きは、1フレームあたりの画素数で測ります。この値は、そよ風の梢と滝とで100倍も違います。そこで、FlowToMusicは、その景色自身の動きに追従する基準で動きを測り直します。MotionOnsetsは、各マスの動きがそのマス自身の直近の水準を超えたときに発火します。静かな映像でも激しい映像でも、音の幅をすべて使います。
- **音の層**:
  - 動きの量が、パッド（持続する和音）の音量と明るさ、ノイズ（水、風）を決めます。
  - 流れの向きが、ノイズの左右の位置を決めます。
  - 動くものの数（BlobCounter）が、鳴る音符の数を決めます。
  - 動き出したマスが、場面の音階で音符を鳴らします。上の行ほど高く、左右は列の位置どおりです。
- **和音**: パッドは場面の音階の和音を鳴らします。1/fの揺らぎが向きを変えたときや、動きが急に増えたときに、別の和音へ移ります。音符は、和音の構成音に寄ります。
- **分散和音**: 動きの向きがはっきりしたマス（車、渡る人波）は、和音をたどる短い音の並びを加えます。動きに合わせて上がるか下がり、動きの向きに沿って左右に動きます。
- **アプリ**: 映像の上にステージを重ねます。動いたところのマスが光り、流れに沿って筋が走り、音符が鳴った場所から波紋が広がります。**Picture** で映像を消せます。

グラフとアプリの構成:

- **`otoshigure_core`**: 解析と音楽。どこでも動くノードだけを使います（デバイスもファイルも使いません）。同じグラフが、組み込みのホストでも動きます。
- **`app`**: 周りのデバイス、ファイル、AI。映像ファイルかカメラの入力、音の出力、LLMへの要求、アプリの操作を受け持ちます。`otoshigure_core` は、GraphProxyノードを通して動かします。
- **アプリ**（`/app`）: 開始と停止、映像かカメラか、クリップの選択、ステージの下の映像、場面・雰囲気・説明文、AIのキー。

```text
otoshigure/
├── flows/default.vnf/
│   ├── app/                    # Webアプリ（index.html + nonoha-client）
│   └── graphs/
│       ├── otoshigure_core.vng/    # 解析と音楽（どこでも動く）
│       └── app.vng/            # デバイス、ファイル、AI。data/footage/ にクリップがある（local/ は公開しない）
├── plugins/
│   ├── user-nodes/             # このワークスペースのノードとビュー（揺らぎ、音楽への対応づけ）
│   ├── cv-nodes/               # submodule: OpenCVのノード
│   ├── audio-nodes/            # submodule: 音の合成と出力
│   └── genai-nodes/            # submodule: LLMのノード
├── nonoha-engine/              # submodule: engine（nonoha-coreとeditorを含む）
└── tools/                      # 開発用の道具（「開発」を参照）
```

## 必要なもの

- Windows、macOS、Linuxのいずれかと、音の出力デバイス
- Python 3.11と [uv](https://docs.astral.sh/uv/)
- Webカメラ（任意）
- AIのAPIキー（任意）: Gemini（無料枠）、OpenRouter、Anthropicのいずれか。キーがなくても、音は鳴り続けます。

このワークスペースは、nonoha engine 1.1を使います（開発中。submoduleとして含まれます）。

## はじめかた

submoduleごと、`otoshigure` という名前のフォルダーに取得します（nonohaは、フォルダー名をワークスペース名として使います）。

```bash
git clone --recurse-submodules https://github.com/viestyle-dev/otoshigure.git otoshigure
cd otoshigure
uv sync
uv run python tools/make_test_footage.py   # 合成のテスト用クリップ（「映像の素材」を参照）
```

次のどちらかで動かします。

- **nonoha Hub**: フォルダーを外部ワークスペースとして追加し、そのページからengineを起動します。
- **コマンドライン**:

  ```bash
  uv run nonoha-engine/main.py --vnf flows/default.vnf --plugins ./plugins
  ```

  アプリは <http://127.0.0.1:8000/app/>、editorは <http://127.0.0.1:8000/editor/?engine-uri=127.0.0.1:8000> で開きます。

**Start** を押すと、すぐに音が鳴ります。先に音量を下げてください。

Linuxでは、音のノードとOpenCVのノードに、PortAudioとOpenGLのランタイムライブラリが必要です（`sudo apt install libportaudio2 libgl1`）。

## 映像の素材

映像ファイルを `flows/default.vnf/graphs/app.vng/data/footage/` に置くと、アプリのクリップのメニューに出ます。nonoha Hubで取得したワークスペースには、ここにサンプルのクリップが入っています（下の表）。アプリは、川のクリップで開きます。

git cloneでは、サンプルのクリップは入りません（映像はgitで管理していません）。表のリンクから、同じフォルダーにダウンロードしてください。`tools/make_test_footage.py` は、揺れる・流れる・横切る動きの入った合成クリップ（`test_sway.mp4`）を書き出します。カメラは、ファイルがなくても使えます。

解析は、320×180の白黒画像にオプティカルフローをかけて行います。そのため、固定したカメラ（三脚か、安定したドローン）で撮った、穏やかで途切れない動きが向いています。人物を特定できないクリップを選んでください。AIを使うと、プレビューの画像がLLMの提供元に送られます（無料枠では、入力が学習に使われることがあります）。

クリップは、元の速さで再生します。時計は15 Hzで、30 fpsのクリップは1回に2フレームを読み、`ValuesGetLast` が最新の1枚だけを先へ渡します（プレビューと解析が扱うのは、1回に1フレームです）。フレームはすべてデコードし、読むときに640×360に縮めます（cv-nodesのVideoFileCaptureの読み方を参照）。

- Windows（Media Foundation）とmacOS（AVFoundation）は、GPUでデコードと縮小を行います。4Kのクリップでも、小さいクリップとほぼ同じ負荷で読めます。
- LinuxとRaspberry Piは、`ffmpeg` コマンドがあればそれで読みます（`sudo apt install ffmpeg`）。ハードウェアのデコーダーがあれば使います。
  - Raspberry Pi 5はHEVCです（H.264はCPUでデコードします）。
  - Raspberry Pi Zero 2 Wと4は、1080p30までのH.264です。
  - `ffmpeg` がなければ、OpenCVのFFmpegが全フレームをCPUで変換します（4Kの24〜30 fpsで、約1コア分）。

サンプルのクリップ（nonoha Hubのワークスペースに同梱。720p。断りがなければMixkit）:

| 場面 | クリップ | 備考 |
| --- | --- | --- |
| forest | [Autumn maple leaves being moved by the wind](https://mixkit.co/free-stock-video/autumn-maple-leaves-being-moved-by-the-wind-1611/)（51秒） | 見上げる構図、揺れる葉 |
| forest | [Sunlight through the branches being moved by the wind](https://mixkit.co/free-stock-video/sunlight-through-the-branches-being-moved-by-the-wind-3969/)（16秒） | 逆光の中で揺れる枝 |
| forest | [Gloomy forest full of trees during a rainy afternoon](https://mixkit.co/free-stock-video/gloomy-forest-full-of-trees-during-a-rainy-afternoon-22729/)（8秒） | 静かな場面。雨の木立で、動きは小さい。カメラのずれを取り除き、つなぎ目をなめらかに加工 |
| forest | [The wind gently moves the forest's lush vegetation on a foggy day](https://mixkit.co/free-stock-video/the-wind-gently-moves-the-forests-lush-vegetation-on-a-50870/)（14秒） | 静かな場面。霧の森で、葉がわずかに揺れる。つなぎ目をなめらかに加工 |
| river | [Small river in the forest](https://mixkit.co/free-stock-video/small-river-in-the-forest-4374/)（21秒） | 途切れない流れ。アプリはこれで開く |
| crosswalk | [Crowds of people cross a street junction](https://mixkit.co/free-stock-video/crowds-of-people-cross-a-street-junction-4401/)（20秒） | 高い位置からのタイムラプス。人は小さい |
| crosswalk | [Shibuya Crossing, Tokyo, Japan](https://commons.wikimedia.org/wiki/File:Shibuya_Crossing,_Tokyo,_Japan_(video).webm)（Basile Morin撮影、Wikimedia Commons、CC BY-SA 4.0、19秒） | 等速。高い位置から。広い構図のカットだけをつないだもの |
| traffic | [Aerial view of city traffic at night](https://mixkit.co/free-stock-video/aerial-view-of-city-traffic-at-night-11/)（13秒） | 大通りと橋 |
| traffic | [City traffic at night](https://mixkit.co/free-stock-video/city-traffic-at-night-1151/)（27秒） | 空撮、街の明かり |

ほかに向いているクリップ（同梱していません。各自で `data/footage/local/` にダウンロードしてください）:

| 場面 | クリップ | 備考 |
| --- | --- | --- |
| forest | [Tall trees swaying in the wind](https://www.pexels.com/video/tall-trees-swaying-in-the-wind-8573570/)（Pexels、4K、36秒） | 見上げる構図、穏やかな揺れ |
| forest | [Swaying leaves of the trees in the forest](https://www.pexels.com/video/swaying-leaves-of-the-trees-in-the-forest-6937083/)（Pexels、4K、10秒） | つなぎ目が目立たない、梢 |
| river | [Flowing river, river stream](https://pixabay.com/videos/flowing-river-river-river-stream-317508/)（Pixabay、4K） | 途切れない流れ |
| river | [Flowing water over rocks](https://pixabay.com/videos/flowing-water-river-stream-323177/)（Pixabay、2880×2160） | 澄んだ水、岩 |
| crosswalk | [Aerial view of urban pedestrian crossing](https://www.pexels.com/video/aerial-view-of-urban-pedestrian-crossing-30935166/)（Pexels、4K、17秒） | 真上から。顔は特定できない |

各クリップには、それぞれのサイトのライセンスが適用されます:
[Mixkit Stock Video Free License](https://mixkit.co/license/#videoFree)、
[Pexels License](https://www.pexels.com/license/)、
[Pixabay Content License](https://pixabay.com/service/license-summary/)。

- Mixkitのサンプルは、配布が認められているFree Licenseのクリップです。渋谷のクリップは [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) です（クレジットと変更点は [NOTICE](NOTICE)）。Mixkitには、個人利用に限るRestricted Licenseのクリップもあるので、各ページで確かめてください。
- PexelsとPixabayのクリップは、ファイルのまま配ることができません。これらと、配れないほかのクリップは、`data/footage/local/` に置いてください。アプリはこのフォルダーのクリップもメニューに出し、公開するワークスペースからはフォルダーごと外れます（pyproject.tomlの `[tool.nonoha-hub.publish].exclude`）。

ワークスペースのサムネイルとギャラリー（`media/`）は、アプリがサンプルのクリップを再生している画面です。

## AI（任意）

AIを使うと、`LLMInterpret` が最新のプレビュー画像と動きの計測値を提供元に送ります。送るのは、多くて20秒に1回、1日100回までです。返ってきた答えで、場面・雰囲気・説明文が決まります。

キーは、アプリの **AI key** のダイアログで入力します。editorのEnvironment設定、nonoha Hubのワークスペースのページ、ワークスペースの `.env` ファイルでも設定できます。キーは環境値です。このマシンの中にとどまり、グラフには保存されません。

提供元、費用、上限については、[genai-nodes](https://github.com/viestyle-dev/genai-nodes) を見てください。

## 開発

```bash
uv run --with pytest pytest plugins/user-nodes/tests   # このワークスペースのノード
cd tools/portability && uv run pytest -q              # 組み込みランタイムのPython（3.13）でのotoshigure_core
```

- `tools/layout/`: グラフのeditor用の配置（`settings.json`）を、`graph.json` と `node_shapes.json`（各ノードのポート）から、editorのグリッドに合わせて書き出します。engineを止めてから実行してください。editorで整えた配置は置き換わります。
- `tools/portability/`: `otoshigure_core` を、nonoha-coreとどこでも動くノードだけで動かします。組み込みのホストと同じ条件です。
- `tools/dev/`: nonohaの開発用の道具です。
  - `feed_frames.ts`: 動いているengineに、合成のフレームを送ります。
  - `measure_reader.py <clip>`: このマシンでどの映像の読み方が使えるか、ハードウェアでデコードするか、1フレームあたりのCPUを示します。
  - `measure_core.py [clip]`: `otoshigure_core` が再生1秒あたりに使うCPUを示します（MacやRaspberry Piの確認用）。
- ビューのmanifest（各プラグインのPythonパッケージ内の `<package>/static/views/manifest.json`）は、nonoha-editorの `packages/nonoha-views/bin/view-manifest.mjs` で、ビューのモジュールから作ります（[CONTRIBUTING.md](CONTRIBUTING.md) を参照）。

## コントリビュート

コントリビュートを歓迎します。[CONTRIBUTING.md](CONTRIBUTING.md) を見てください。プルリクエストには、[nonoha CLA](CLA.md) への署名が必要です（最初のPRで一度コメントするだけで、nonohaのリポジトリ全体に有効です）。

## セキュリティ

脆弱性の報告のしかたは、[SECURITY.md](SECURITY.md) を見てください。

## ライセンス

Apache License 2.0です。[LICENSE](LICENSE) と [NOTICE](NOTICE) を見てください。submoduleには、それぞれのライセンスがあります。nonoha-engineはAGPL-3.0（または商用ライセンス）、cv-nodes・audio-nodes・genai-nodesはApache-2.0です。`data/footage/` のサンプルのクリップには、それぞれのライセンスが適用されます。`mixkit-*.mp4` はMixkit Stock Video Free License、`commons-*.mp4` はCC BY-SA 4.0です（[NOTICE](NOTICE) を参照）。
