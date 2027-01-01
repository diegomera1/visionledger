# VisionLedger

**In development · Synthetic data only · Verified locally**

[Watch the local demo · 53 s](docs/demo.mp4) · [English captions](docs/demo.en.vtt) · [Subtítulos en español](docs/demo.es.vtt)

[Español](README.es.md) · [Evaluation](docs/evidence.md) · [Model card](docs/model-card.md) · [API](contract/openapi.json) · [Study guide](docs/study.md)

A warehouse analyst wants to check which shipment crossed a line and when. A count alone cannot settle a discrepancy. VisionLedger finds crossings in generated conveyor footage, extracts a short clip, links it to an exact source frame and records the reviewer’s decision independently.

![Inspector with an original synthetic tote, clip controls and the corresponding frame](docs/images/crossing.png)

## What was measured

An initial run detected 18 of 20 labeled crossings on three development recordings. A change to separate close foreground regions recovered two misses on those same recordings. On two additional recordings held back during that change, 13 of 15 crossings matched, with zero extra crossing events. **Two overlapping cartons were missed.** The [evaluation view](docs/images/evaluation.png) links to the original missed frames. This is a small controlled experiment from one generator.

## Reproduce

Tested on Apple silicon with Python 3.12.14, uv 0.14.0, Node 24.22.3, npm 11, OpenCV 4.14.0 and FFmpeg 9.0. A POSIX shell, FFmpeg with libx264, and a browser with H.264 playback are required. Install the dependencies from the lockfiles. No camera, cloud account, external model or API key is needed.

```sh
npm ci --ignore-scripts
npm run setup
npm run build
npm run dev
```

Visit [the local explorer](http://127.0.0.1:6216/). First setup trains the classifier on 600 generated crops and builds five videos. Startup applies two migrations locally. It creates an ignored private importer key in `.dev.vars`, verifies each digest, stages media and activates one complete catalog. Stop with Control+C. The local state persists under `.local`.

### Demo in under two minutes

1. Select **Tote** on the inbound dock. Play the evidence clip. Use the crosshair to return to the crossing.
2. Choose **Full recording**. In the captured dataset this is zero-based frame 107, at 5.35 seconds. The extracted clip seeks to 1.50 seconds. At 20 frames per second, the clip starts at frame 77.
3. Filter **Dispatch lane**, **Carton**, **5 – 10 sec**. Inspect the result at 9.20 seconds. Switch to the local reviewer, record a decision, then open **File details & history** and verify the clip.
4. In **Evaluation**, switch between held-out and tuning results. Select the two amber reference boxes. They identify ground truth that the detector missed.
5. Keep the studio open and run the read-only MCP client from a second terminal.

```sh
npm run mcp -- --kind carton --line dispatch --start 9000 --end 10000
npm run mcp -- --all
```

The client launches a separate stdio server process. It resolves the same catalog through the Worker, verifies clip bytes, and prints a local evidence link including dataset and event IDs. [MCP protocol and API behavior](docs/interface.md).

## Engineering walkthrough

![Can a result lead back to its frame?](docs/decision.en.svg)

Follow one time-stamped event to the exact clip and frame. Then inspect the two overlapping cartons that the detector missed. The result describes these synthetic scenes only.

[Reproduce the checks](docs/evidence.md) · [Study guide](docs/study.md) · [AI assistance](docs/AI-ASSISTANCE.md)

## Architecture

```mermaid
flowchart LR
  G[Original synthetic scene] --> F[FFmpeg source MP4]
  G --> L[Reference annotations]
  T[Independent training crops] --> M[OpenCV linear SVM]
  F --> D[Foreground boxes and classification]
  M --> D
  D --> K[Track and count crossings]
  K --> E[Compare labels and predictions]
  L --> E
  K --> X[Extract clip and still]
  F --> X
  E --> I[Local importer]
  X --> I
  I --> W[Hono Worker]
  W --> R[(R2 clip and source objects)]
  W --> B[(D1 index and review history)]
  U[React inspector] --> W
  C[MCP client] --> S[Read-only stdio server]
  S --> W
```

Python performs generation, inference and encoding on the local machine. The Worker handles access, filtering, byte ranges and review conflicts. [Why the boundary matters](docs/adr/001-local-analysis.md).

## Tests and evidence

```sh
npm run lint
npm run pytests
npm test
uv run --frozen python -m vision.proof
npm run measure
```

For the Playwright suite use installed Google Chrome with H.264 support. On Linux use `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH="$(command -v google-chrome)" npm run e2e`. On macOS use the following command or an equivalent local browser path.

```sh
PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" npm run e2e
```

The tests run on an isolated local Worker at port 6416. The [recorded metrics](results/measurements.json), [manifest](results/manifest.json) and [frame checks](results/proof.json) are from the captured run. A fresh run stores its own measurements and does not overwrite this record.

## Limitations and cost

The first frame must show a clear stationary belt. The detector assumes one direction and a known scale. Review access is simulated. No arbitrary footage, cameras or people are supported. A digest checks consistency only. No chain of custody is claimed.

Cloud spend for local testing was USD 0. Compute, storage, electricity and network costs on another system depend on the workload. The recorded synthetic media totaled 9,359,595 bytes. A hosted review would require private storage, access policies, retention, bandwidth estimates, independent evaluation and approval. Check [R2](https://developers.cloudflare.com/r2/pricing/), [D1](https://developers.cloudflare.com/d1/platform/pricing/) and [Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/) before proposing a budget.

[MIT](LICENSE) covers the original code, synthetic fixtures and locally generated model so they can be inspected and reused. The dependencies retain their licenses. See [model provenance](docs/model-card.md), [security](SECURITY.md), [contributing](CONTRIBUTING.md) and [AI assistance](docs/AI-ASSISTANCE.md).
