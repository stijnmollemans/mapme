"""Command line: ``mapme serve`` (local UI/API) and ``mapme convert`` (file to export)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from mapme import __version__
from mapme.export import export
from mapme.net import LOCAL_HOSTS
from mapme.parsers import ParseError, parse_any
from mapme.segment import build_trace


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mapme", description="MapMe " + __version__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    serve = sub.add_parser("serve", help="start the local web app")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument(
        "--exit-with-parent",
        type=int,
        metavar="PID",
        help="stop when process PID ends (used by the desktop app)",
    )

    conv = sub.add_parser("convert", help="turn a reasoning trace file into an export")
    conv.add_argument("input", type=Path)
    conv.add_argument("output", type=Path)
    conv.add_argument(
        "--format", choices=["json", "csv", "graphml", "markdown", "pdf"], default="json"
    )
    conv.add_argument("--prompt", default="")
    conv.add_argument(
        "--include-raw",
        action="store_true",
        help="also export raw reasoning text (may contain harmful content; see spec N3)",
    )

    args = parser.parse_args(argv)
    if args.cmd == "serve":
        if args.host not in LOCAL_HOSTS:
            print("MapMe only listens on localhost (spec N1).", file=sys.stderr)
            return 2
        import uvicorn

        from mapme.server import create_app

        if args.exit_with_parent:
            from mapme.lifecycle import exit_when_process_ends

            exit_when_process_ends(args.exit_with_parent)
        print(f"MapMe {__version__} on http://{args.host}:{args.port}")
        uvicorn.run(create_app(), host=args.host, port=args.port, log_level="warning")
        return 0

    try:
        raw = parse_any(args.input.read_text(encoding="utf-8"))
    except ParseError as e:
        print(f"Cannot read trace: {e}", file=sys.stderr)
        return 1
    trace = build_trace(raw, prompt=args.prompt, adapter="import")
    export(trace, args.format, args.output, include_raw=args.include_raw)
    print(f"{len(trace.nodes)} steps written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
