from vision.client import call, connect


async def test_stdio_tools_are_read_only_and_refuse_unsafe_inputs() -> None:
    async with connect() as server:
        methods = {t.name for t in (await server.list_tools()).tools}
        assert methods == {"inspect_crossing", "search_crossings"}
        assert await call(server, "search_crossings", {"from_ms": 2500, "to_ms": 2500}) == {
            "error": "invalid_window"
        }
        assert await call(server, "search_crossings", {"line": "http://invalid.example/"}) == {
            "error": "invalid_filter"
        }
        assert await call(server, "inspect_crossing", {"event_id": "not-valid", "batch": "bad"}) == {
            "error": "invalid_reference"
        }
