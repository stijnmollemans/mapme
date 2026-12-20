"""Bundle the Python core (with the built UI) into one executable for the Tauri sidecar.

Run from the repository root after `npm run build` in ui/:
    uv run --with pyinstaller python desktop/scripts/build_sidecar.py

Tauri expects the binary at src-tauri/binaries/mapme-server-<target-triple>[.exe].
"""

from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "src" / "mapme" / "ui"
OUT = ROOT / "desktop" / "src-tauri" / "binaries"


def target_triple() -> str:
    out = subprocess.run(["rustc", "-vV"], capture_output=True, text=True, check=True).stdout
    return next(line.split(": ")[1] for line in out.splitlines() if line.startswith("host: "))


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--target",
        help="Rust target triple to name the binary for (default: host). Used for Windows ARM64, "
        "where the x64 sidecar runs under the built-in x64 emulation.",
    )
    args = parser.parse_args(argv)
    if not (UI / "index.html").is_file():
        print("Build the UI first: cd ui && npm ci && npm run build", file=sys.stderr)
        return 1
    triple = args.target or target_triple()
    sep = ";" if platform.system() == "Windows" else ":"
    work = ROOT / "build" / "sidecar"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--onefile",
            "--noconfirm",
            "--clean",
            "--name",
            "mapme-server",
            "--distpath",
            str(work / "dist"),
            "--workpath",
            str(work / "work"),
            "--specpath",
            str(work),
            "--add-data",
            f"{UI}{sep}mapme/ui",
            "--collect-submodules",
            "uvicorn",
            "--collect-data",
            "fpdf",
            str(ROOT / "src" / "mapme" / "__main__.py"),
        ],
        check=True,
        cwd=ROOT,
    )
    exe = ".exe" if platform.system() == "Windows" else ""
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"mapme-server-{triple}{exe}"
    shutil.copy2(work / "dist" / f"mapme-server{exe}", target)
    print(f"sidecar: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
