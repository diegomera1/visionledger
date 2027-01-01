# Security policy for VisionLedger

This repository is intended for source review and isolated demonstrations. Run it on loopback. Never expose the demo server or its sample accounts to the internet. Use only local, synthetic fixtures. Do not paste credentials or real records into issues, logs, screenshots or pull requests. Keep local settings and generated data out of Git.

## Trust boundary

Loopback only. Use original synthetic clips. No camera capture, real footage, biometrics, untrusted media, remote URLs or arbitrary model files. FFmpeg and OpenCV are local parsers for known fixtures. The importer uses a generated token outside Git. Browser mutations require an opaque session and CSRF token. The role picker is for local testing and cannot prove identity. The MCP process exposes two read-only tools. Hashes check content consistency. They do not establish who recorded a video.

## Reporting

Report concerns privately to the repository owner through an established private channel. If GitHub private vulnerability reporting is available, use it. Include the affected commit, expected and observed behavior, and a minimal synthetic regression case. Do not test anyone else’s service. If credentials are ever disclosed, notify their owner privately and arrange revocation before any cleanup.

Only the current development branch is maintained. Review security advisories and rerun negative cases before any release.
