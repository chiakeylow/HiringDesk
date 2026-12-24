"""Write the API schema the frontend generates its typed client from."""

import json
import sys
from pathlib import Path

from app.main import app

OUTPUT = Path(__file__).resolve().parents[2] / "frontend" / "lib" / "api" / "openapi.json"


def render_schema() -> str:
    return json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    OUTPUT.write_text(render_schema(), encoding="utf-8")
    sys.stdout.write(f"Wrote {OUTPUT}\n")
