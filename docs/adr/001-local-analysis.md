# ADR 001 · Analyze locally and deliver referenced media through a Worker

**Accepted for the portfolio lab.**

## Decision

Training and decoding use Python, OpenCV and the system [FFmpeg command](https://ffmpeg.org/ffmpeg.html) in a POSIX environment. Hono serves the application and byte ranges from a local Worker. The [R2 binding](https://developers.cloudflare.com/r2/api/workers/workers-api-reference/) stores the original MP4s, clips and stills by content hash. The [D1 local database](https://developers.cloudflare.com/d1/best-practices/local-development/) indexes batch metadata, events, role sessions and reviewer changes.

A private importer stages files first. It checks byte counts, type signatures and content hashes. The manifest is validated as a unit, including references, frame and clip boundaries and metric consistency. A D1 batch commits the dataset, event rows, recording rows and active pointer. A failed manifest cannot replace the currently visible catalog. Unreferenced objects cannot be read through the media route. Source IDs and click targets include the batch so an earlier link can still resolve to the original run. Review writes require the active batch and the current event revision.

## Alternatives considered

Putting FFmpeg decoding and model training into a request would make latency and resource use depend on video length. Calling a commercial vision service would require an external trust boundary, budget and licensed inputs. A rules-only color detector is simpler, but does not exercise model training or quantify feature-based classification. This implementation keeps encoding and evaluation reproducible and gives the Worker a narrow read and review role.

## Tradeoffs

The small scene generator offers exact labels and reproducible errors while limiting generalization. Hash-named files identify bytes but cannot establish the authorship or authenticity of the recorded event. Media staging and D1 are different systems. An interrupted import can leave storage objects and staging rows that require retention and reconciliation. This demo does not delete older batches. The active pointer selects whichever valid local manifest the trusted importer most recently completed.

The role switcher is a teaching control. A hosted version would require authenticated principals, access per organization, managed secrets, data retention, provenance checks and an independent decision about what data can legally be collected. No hosted configuration is enabled.
