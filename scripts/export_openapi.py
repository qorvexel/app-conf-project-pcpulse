import json
import os
import sys
from importlib import import_module
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    sys.path.insert(0, str(ROOT))
    os.environ.setdefault("DATABASE_URL", "postgresql://unused@127.0.0.1:1/unused")
    app = import_module("main").app
    target = ROOT / "docs" / "openapi.json"
    content = json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n"
    target.write_text(content, encoding="utf-8", newline="\n")
    print(f"docs/openapi.json: {target.stat().st_size} bytes")


if __name__ == "__main__":
    main()
