# Contributing to VisionLedger

Start with the English or Spanish README and the architecture decision records. Open a focused branch. Describe the failing case first, then implement the smallest change that fixes it. Include a negative test and a short note on the tradeoff. Keep user-facing changes keyboard accessible, verify a narrow viewport, and use fictional fixtures.

## Local gates

Use Python 3.12, uv, FFmpeg with libx264 and Node 24. The README describes setup. Run `npm run lint`, `npm run pytests`, `npm test`, `npm run e2e` and `uv run --frozen python -m vision.proof`. Test again with a fresh measurement. Explain any change in the per-scene confusion counts or the mapping between source and clip.

Keep lockfiles in sync. Use a separate database or local state for tests. Never run cleanup scripts against shared resources. Document any AI assistance, the code you inspected yourself, the checks you ran, and what remains unverified. Commit messages should describe an actual change. Do not publish packages, data or deployments from CI.
