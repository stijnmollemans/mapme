"""Command line: ``mapme serve`` (UI/API), ``convert``, ``analyse`` (batch) and ``schema``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from mapme import __version__
from mapme.analysis import analysis_schema, to_analysis
from mapme.export import FORMATS, _csv, export
from mapme.load import read_trace
from mapme.net import LOCAL_HOSTS
from mapme.parsers import ParseError
from mapme.signals import describe, find_signals, is_complete, place
from mapme.trace import Trace

TRACE_SUFFIXES = {".txt", ".json", ".ndjson", ".jsonl", ".sse", ".md"}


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
        "--format",
        choices=FORMATS,
        default="json",
        help="analysis: for code and AI models, with signals; json: can be read back by MapMe",
    )
    conv.add_argument("--prompt", default="")
    conv.add_argument(
        "--include-raw",
        action="store_true",
        help="also export raw reasoning text (may contain harmful content; see spec N3)",
    )

    ana = sub.add_parser(
        "analyse",
        help="check many traces for signals (wrong calculations, loops, mismatching answers)",
    )
    ana.add_argument("inputs", nargs="+", type=Path, help="files or folders")
    ana.add_argument(
        "--format",
        choices=list(_FORMATS),
        default="text",
        help="jsonl: one full analysis per line, for code and AI models",
    )
    ana.add_argument("--output", type=Path, help="write to this file instead of the screen")
    ana.add_argument(
        "--fail-on-signals",
        action="store_true",
        help="exit with code 3 when a trace has signals (for scripts and CI)",
    )

    sub.add_parser("schema", help="print the JSON Schema of the analysis export")

    args = parser.parse_args(argv)
    if args.cmd == "schema":
        print(json.dumps(analysis_schema(), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "analyse":
        return _analyse(args)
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
        trace = read_trace(args.input, prompt=args.prompt)
    except ParseError as e:
        print(f"Cannot read trace: {e}", file=sys.stderr)
        return 1
    try:
        export(trace, args.format, args.output, include_raw=args.include_raw)
    except OSError as e:
        return _cannot_write(args.output, e)
    print(f"{len(trace.nodes)} steps written to {args.output}")
    return 0


def _cannot_write(path: Path, error: OSError) -> int:
    print(f"Cannot write {path}: {error.strerror}", file=sys.stderr)
    return 1


def _analyse(args: argparse.Namespace) -> int:
    """H5: signals for a batch of traces. One unreadable file does not stop the rest."""
    files: list[Path] = []
    for path in args.inputs:
        if path.is_dir():
            files += sorted(p for p in path.iterdir() if p.suffix.lower() in TRACE_SUFFIXES)
        elif "*" in path.name:  # Windows shells leave wildcards to the program
            files += sorted(path.parent.glob(path.name))
        else:
            files.append(path)
    if not files:
        print("No trace files found.", file=sys.stderr)
        return 1

    results, failed = [], 0
    for path in files:
        try:
            results.append((path, read_trace(path)))
        except ParseError as e:
            failed += 1
            print(f"Cannot read trace: {e}", file=sys.stderr)
    text = _FORMATS[args.format](results)
    if args.output:
        # The BOM makes Excel show accents correctly.
        encoding = "utf-8-sig" if args.format == "csv" else "utf-8"
        try:
            args.output.write_text(text, encoding=encoding, newline="")
        except OSError as e:
            return _cannot_write(args.output, e)
        print(f"{len(results)} traces checked, written to {args.output}")
    else:
        print(text)
    if failed:
        return 1
    return 3 if args.fail_on_signals and any(find_signals(t) for _, t in results) else 0


def _rows(results: list[tuple[Path, Trace]]) -> list[dict]:
    rows = []
    for path, trace in results:
        index = {n.id: i for i, n in enumerate(trace.nodes, start=1)}
        rows.append(
            {
                "file": str(path),
                "model": trace.meta.model,
                "steps": len(trace.nodes),
                "complete": is_complete(trace),
                "signals": [
                    {
                        **s.to_dict(),
                        "step": index[s.node_id] if s.node_id else None,
                        "place": place(s, index),
                        "text": describe(s, index),
                    }
                    for s in find_signals(trace)
                ],
            }
        )
    return rows


def _as_text(results: list[tuple[Path, Trace]]) -> str:
    out = []
    for r in _rows(results):
        found = len(r["signals"])
        out.append(f"{r['file']}: {r['steps']} stappen, {found or 'geen'} signalen")
        out += [f"  {s['place']}: {s['text']}" for s in r["signals"]]
    return "\n".join(out)


def _as_csv(results: list[tuple[Path, Trace]]) -> str:
    """One row per signal; a trace without signals keeps one row, so none goes missing."""
    header = ["file", "model", "steps", "step", "signal", "text"]
    rows = []
    for r in _rows(results):
        for s in r["signals"] or [{"step": "", "kind": "", "text": ""}]:
            step = "antwoord" if s["step"] is None else s["step"]
            rows.append([r["file"], r["model"], r["steps"], step, str(s["kind"]), s["text"]])
    return _csv(header, rows)


def _as_json(results: list[tuple[Path, Trace]]) -> str:
    return json.dumps(_rows(results), ensure_ascii=False, indent=2)


def _as_jsonl(results: list[tuple[Path, Trace]]) -> str:
    return "\n".join(to_analysis(trace, indent=None) for _, trace in results)


_FORMATS = {"text": _as_text, "csv": _as_csv, "json": _as_json, "jsonl": _as_jsonl}


if __name__ == "__main__":
    raise SystemExit(main())
