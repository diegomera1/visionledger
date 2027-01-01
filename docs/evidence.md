# Local measurement record

The captured run used macOS arm64, Python 3.12.14, OpenCV 4.14.0, NumPy 2.6.0 and FFmpeg 9.0. The application requested a single OpenCV thread. The local GCD build reported 10 through `getNumThreads()`. The measurements should not be characterized as single-core throughput.

## Detection results

One event is a matched crossing. One frame observation is an object in one frame. A match requires the same class, box IoU of at least 0.50 and a unique counterpart. Crossings allow an absolute time difference of five frames, or 250 ms. Frame boxes require the exact frame and centers within the same inspection zone. Unmatched predictions count as extra. Unmatched references count as missed.

| Stage | Subset | Correct | Extra | Missed | Precision | Recall |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Before adjacent-pair changes | 3 tuning videos, crossings | 18 | 0 | 2 | 100% | 90% |
| After adjacent-pair changes | Same 3 videos, crossings | 20 | 0 | 0 | 100% | 100% |
| Additional diagnostic | 2 held-out videos, crossings | 13 | 0 | 2 | 100% | 86.67% |
| Recorded run | 1,200 tuning frames, object boxes | 1,241 | 3 | 29 | 99.76% | 97.72% |
| Recorded run | 800 held-out frames, object boxes | 877 | 0 | 110 | 100% | 88.86% |

The two misses were cartons in the returns recording at 11.60 s and 12.40 s. The viewer can replay these [reference frames](images/miss.png). Use the small denominators with every score. No real-world accuracy is implied. The high precision partly reflects conservative abstention on joined objects.

[First results](../results/baseline.json) · [Tuning results](../results/tuned.json) · [First reserved diagnostic](../results/holdout.json) · [Full run with raw timings](../results/measurements.json)

## Timing

Nearest-rank percentiles over all decoded frames. Per-frame scores cover foreground extraction, features and classification, excluding decoding. Pipeline time also covers decoding and track consolidation. It excludes synthetic generation, model training, clip encoding, import, UI and network. The captured run was separate from the first tuning and diagnostic measurements.

| Split | p50 per frame | p95 per frame | Pipeline total |
| --- | ---: | ---: | ---: |
| Tuning | 0.6671 ms | 1.0651 ms | 1,123.37 ms |
| Held out | 0.7546 ms | 1.1713 ms | 894.76 ms |

Reproduce a fresh measurement with `npm run measure`. Timing and batch hashes will vary. Results are stored under a new trial directory.

## Evidence integrity

The [manifest](../results/manifest.json) binds every event to its recording, three-second clip, still, offset, votes and region. [All 33 frame checks](../results/proof.json) matched the nearest tested source frame. The spatial comparison includes the moving edges and compares the cited frame against the adjacent frames. The largest clip mean absolute error on the 0–255 pixel scale was 1.9936. The largest JPEG error was 2.8839. Both thresholds were set in `vision/proof.py`.

The browser suite downloaded and verified five recordings, 33 clips and 33 stills via the R2 binding. A separate MCP process inspected all 33 clip keys. A link opened in a fresh local browser at frame 184 and 9.20 s, matching the selected item. The original clip and an unrelated valid clip were also swapped in a negative Python test. The frame check rejected the substitution.

## Quality gates

| Check | Outcome |
| --- | --- |
| Python | 11 tests passed, Ruff and mypy passed |
| TypeScript | 6 Vitest checks passed, including 11 HTTP operations. Type checks, Biome and Vite passed |
| End to end | 6 API and 4 UI tests passed, including a concurrent 200/409 review race, byte ranges, stale references, mobile filters, focus, playback and selected axe scans |
| Isolation | Two consecutive browser runs passed and released the test port after a process-group fix |
| Fresh installation | Rebuilt from a Git archive with matching recorded model hash, sources and events. All three suites passed |
| Dependency lookup | No known findings returned by npm audit or OSV at check time for 47 PyPI and 228 npm coordinates |

These are local results. Remote CI, cloud infrastructure, real-world validation, independent review by Diego and publication remain outside this evidence.
