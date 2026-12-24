from scripts.export_openapi import OUTPUT, render_schema


def test_frontend_schema_matches_the_api() -> None:
    # A stale schema means the typed frontend client no longer matches the API.
    message = "Run: uv run python -m scripts.export_openapi, then npm run api:types"
    assert OUTPUT.read_text(encoding="utf-8") == render_schema(), message
