import json
from pathlib import Path

from app.main import app

spec = app.openapi()
assert sum(map(len, spec["paths"].values())) == 35
Path("openapi.json").write_text(
    json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
)
