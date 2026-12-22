"""Build the static demo page: the real UI with results computed by the real core.

Usage: uv run python scripts/build_demo.py OUT.html   (after ``npm ci`` in ui/)
Samples live in ui/demo/samples.json. The page is one file and needs no server.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from mapme.consistency import outcome
from mapme.export import to_csv
from mapme.load import load_trace
from mapme.server import create_app

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "ui"
GRAPHS = ROOT / "tests" / "fixtures" / "internals"


def sample(client: TestClient, item: dict) -> dict:
    body = {"text": item["text"], "prompt": item["prompt"]}
    view = client.post("/api/import", json=body).raise_for_status().json()
    if item.get("model"):
        view["meta"]["model"] = item["model"]
    url = f"/api/traces/{view['id']}"
    exports = {}
    for raw in (0, 1):
        for fmt in ("analysis", "json", "graphml", "markdown"):
            query = f"{url}/export?format={fmt}&include_raw={bool(raw)}"
            exports[f"{fmt}:{raw}"] = client.get(query).text
        tables = to_csv(load_trace(item["text"], prompt=item["prompt"]), include_raw=bool(raw))
        exports[f"csv:{raw}"] = "\n".join(f"### {k}\n{v}" for k, v in tables.items())
    raw_texts = {
        n["id"]: client.get(f"{url}/nodes/{n['id']}/raw?confirm=true").json()["text"]
        for n in view["nodes"]
    }
    return {
        **item,
        "outcome": outcome(view["answer"]),
        "view": view,
        "raw": raw_texts,
        "exports": exports,
    }


def graph(client: TestClient, item: dict) -> dict:
    path = GRAPHS / item["file"]
    text = path.read_text(encoding="utf-8")
    body = {"text": text, "filename": path.name}
    view = client.post("/api/internals/import", json=body).raise_for_status().json()
    url = f"/api/internals/graphs/{view['id']}/export?format=graphml"
    exports = {"json": text, "graphml": client.get(url).text, "csv": "In de app: een zip met CSV."}
    return {"name": path.name, "label": item["label"], "text": text, "view": view,
            "exports": exports}  # fmt: skip


def main() -> None:
    client = TestClient(create_app(), base_url="http://localhost")
    items = json.loads((UI / "demo" / "samples.json").read_text(encoding="utf-8"))
    models = client.get("/api/internals/models").json()
    models |= {"extra_installed": False, "install_hint": "Demo: rekenen kan alleen in de app."}
    data = {
        "built": date.today().strftime("%d-%m-%Y"),
        "samples": [sample(client, s) for s in items["traces"]],
        "graphs": [graph(client, g) for g in items["graphs"]],
        "models": models,
    }
    (UI / "demo" / "data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    subprocess.run(["npx", "vite", "build", "--config", "demo/vite.config.ts"], cwd=UI, check=True)

    dist = UI / "demo-dist"
    html = (dist / "index.html").read_text(encoding="utf-8")
    script = next((dist / "assets").glob("*.js")).read_text(encoding="utf-8")
    style = next((dist / "assets").glob("*.css")).read_text(encoding="utf-8")
    html = re.sub(r"\s*<link rel=\"stylesheet\"[^>]*>", "", html)
    html = re.sub(r"\s*<script type=\"module\"[^>]*></script>", "", html)
    script = re.sub(r"</(script)", r"<\\/\1", script, flags=re.I)
    html = html.replace("</head>", f"<style>{style}</style>\n</head>")
    html = html.replace("</body>", f'<script type="module">{script}</script>\n</body>')
    Path(sys.argv[1]).write_text(html, encoding="utf-8")
    print(f"{sys.argv[1]}: {len(html) / 1e6:.1f} MB, {len(data['samples'])} traces")


if __name__ == "__main__":
    main()
