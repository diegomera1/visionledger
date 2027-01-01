# HTTP, media and MCP

[OpenAPI 3.0.3](../contract/openapi.json) describes the eleven HTTP operations. The source schema under `shared/schema.ts` supplies stricter cross-field checks, including a maximum of 150 events per small dataset. All routes require loopback and reject cross-site browser requests.

| Operation | Behavior |
| --- | --- |
| `GET /api/health` and `GET /api/ready` | Process health and presence of a complete catalog |
| `PUT /api/ingest/media/{key}` | Private importer only. A hash identifies the exact submitted bytes. Maximum 8 MiB per file |
| `POST /api/ingest/batch` | Private importer only. Validate the manifest and switch the catalog atomically |
| `GET /api/session` and `POST /api/session` | New sessions start as viewers. A same-origin mutation rotates the cookie and CSRF token when the demo role changes |
| `GET /api/catalog` | Recordings, model card summary and scores for one batch |
| `GET /api/events` | Filter by batch, source code, class, review state, start included and end excluded, with optional result limit |
| `GET /api/events/{id}` | Exact event, source and review history |
| `GET /api/media/{key}` | Session-protected, referenced media. Full body 200, one byte range 206, matching ETag 304 or invalid range 416 |
| `POST /api/events/{id}/review` | Requires reviewer role, exact origin, CSRF, active batch, revision and decision. Stale writes return 409 |

A source frame index is zero-based. The clip starts at `fromMs` and ends just before `toMs`. Seek within the extracted clip to `atMs - fromMs`. Viewer links contain both a batch and event ID. A missing link yields an explicit unavailable state.

## MCP over stdio

Use `uv run --frozen python -m vision.tools` from the repository root to start the [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) server. It opens no inbound network port. Keep the Worker running on 6216. The isolated browser suite selects 6416. No other destination can be selected, and redirects are disabled.

- `search_crossings` accepts an object class, line code, half-open millisecond interval and result limit up to 50. The response includes the dataset ID, time, status and exact viewer link.
- `inspect_crossing` accepts the batch and event ID returned by the first tool. It verifies the retrieved clip in bounded chunks, checks the result identity and returns its digest, verified byte count, recording frame and clip seek time.

```sh
npm run mcp -- --kind tote --line inbound --start 5000 --end 6000
npm run mcp -- --all
```

The client does not ask for import access. It cannot accept an arbitrary target, upload media, change reviews, start a camera or run commands supplied through tool arguments. The 50-item limit covers the 33-event sample. A larger dataset would need pagination before claiming a complete client audit.
