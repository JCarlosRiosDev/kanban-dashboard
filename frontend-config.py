"""Inyectar únicamente la dirección pública y su origen CSP en la copia de CI."""
import json
import os
import re
from pathlib import Path

url = os.environ["API_URL"]
if not re.fullmatch(r"https://[A-Za-z0-9.-]+/api/v1", url):
    raise ValueError("URL pública inválida")
Path("frontend/js/config.js").write_text(
    f"export const API_BASE_URL = {json.dumps(url)};\n", encoding="utf8"
)
html = Path("frontend/index.html")
html.write_text(
    html.read_text(encoding="utf8").replace("http://localhost:8000", url[:-7]),
    encoding="utf8",
)
