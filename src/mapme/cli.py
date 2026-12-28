"""Command line: ``mapme serve`` (UI/API), ``convert``, ``analyse`` (batch), ``schema``,
``test`` (questions to a local model) and ``dataset`` (test results and training data)."""

from __future__ import annotations

import argparse
import http.client
import json
import sys
from pathlib import Path

from mapme import __version__
from mapme.adapters import OllamaAdapter, OpenAICompatAdapter
from mapme.analysis import analysis_schema, message, to_analysis
from mapme.critic import CriticError, OllamaCritic, finish
from mapme.export import FORMATS, _csv, export
from mapme.load import read_series, read_trace
from mapme.net import LOCAL_HOSTS, RemoteNotAllowedError, Transport, http_transport
from mapme.parsers import ParseError
from mapme.signals import Signal, describe, find_signals, is_complete, place
from mapme.summarise import ModelUnavailableError
from mapme.trace import Trace
from mapme.training import (
    Judged,
    Question,
    judge,
    judge_all,
    read_questions,
    summary,
    write_dataset,
)

TRACE_SUFFIXES = {".txt", ".json", ".ndjson", ".jsonl", ".sse", ".md"}


def main(argv: list[str] | None = None, transport: Transport = http_transport) -> int:
    parser = argparse.ArgumentParser(prog="mapme", description="MapMe " + __version__)
    parser.add_argument("--version", action="version", version=f"mapme {__version__}")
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
    ana.add_argument(
        "--lang",
        choices=["en", "nl"],
        default="en",
        help="language of text, csv and json; jsonl is always in English",
    )
    ana.add_argument("--output", type=Path, help="write to this file instead of the screen")
    ana.add_argument(
        "--fail-on-signals",
        action="store_true",
        help="exit with code 3 when a trace has signals (for scripts and CI)",
    )

    ana.add_argument(
        "--check-model",
        metavar="MODEL",
        help="let this reasoning model in Ollama on this computer look for the first wrong step "
        "in each trace; takes minutes per trace, and the model can be wrong",
    )

    sub.add_parser("schema", help="print the JSON Schema of the analysis export")

    test = sub.add_parser(
        "test", help="put a file with questions to a local model and judge the answers"
    )
    test.add_argument("questions", type=Path, help="JSON Lines: question, expected, split")
    test.add_argument("--model", required=True)
    test.add_argument("--runs", type=int, default=1, help="times each question is asked")
    test.add_argument("--adapter", choices=["ollama", "openai"], default="ollama")
    test.add_argument("--base-url", help="another address on this computer, for example of vLLM")
    data = sub.add_parser(
        "dataset", help="turn traces, with their reviews, into test results and training data"
    )
    data.add_argument("inputs", nargs="+", type=Path, help="files or folders")
    data.add_argument("--questions", type=Path, help="JSON Lines: question, expected, split")
    for command in (test, data):
        command.add_argument("--output", type=Path, required=True, help="new folder")
        command.add_argument(
            "--include-raw",
            action="store_true",
            help="also write raw reasoning and the training files (see spec N3)",
        )

    args = parser.parse_args(argv)
    if args.cmd in ("test", "dataset"):
        return _dataset(args, transport)
    if args.cmd == "schema":
        print(json.dumps(analysis_schema(), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "analyse":
        return _analyse(args, transport)
    if args.cmd == "serve":
        if args.host not in LOCAL_HOSTS:
            print("MapMe only listens on localhost (spec N1).", file=sys.stderr)
            return 2
        import uvicorn

        from mapme.server import create_app, interface_dir

        if args.exit_with_parent:
            from mapme.lifecycle import exit_when_process_ends

            exit_when_process_ends(args.exit_with_parent)
        if not interface_dir().is_dir():
            print(
                "MapMe was installed without the web interface, so the browser shows no page. "
                "See https://github.com/stijnmollemans/mapme#install",
                file=sys.stderr,
            )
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


def _dataset(args: argparse.Namespace, transport: Transport) -> int:
    """T1-T5: judge runs and write the results, and with --include-raw the training files."""
    if args.output.exists() and (not args.output.is_dir() or any(args.output.iterdir())):
        print(f"{args.output} is not empty; choose a new folder.", file=sys.stderr)
        return 2
    questions: list[Question] = []
    if args.questions:
        try:
            questions = read_questions(args.questions.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, ParseError) as e:
            print(f"Cannot read {args.questions}: {e}", file=sys.stderr)
            return 1
    if args.cmd == "test":
        return _test(args, questions, transport)
    traces, failed = _read_all(args.inputs, skip=args.questions)
    if not traces:
        print("No traces found.", file=sys.stderr)
        return 1
    items = judge_all(traces, questions)
    return _write_results(args, items) or (1 if failed else 0)


def _test(args: argparse.Namespace, questions: list[Question], transport: Transport) -> int:
    """T1: the traces are saved one by one, so that stopping halfway loses nothing."""
    if args.runs < 1:
        print("--runs must be at least 1.", file=sys.stderr)
        return 2
    options = {"model": args.model, "transport": transport}
    if args.base_url:
        options["base_url"] = args.base_url
    try:
        cls = OllamaAdapter if args.adapter == "ollama" else OpenAICompatAdapter
        adapter = cls(**options)
    except (RemoteNotAllowedError, ValueError) as e:
        print(f"Cannot use this model: {e}", file=sys.stderr)
        return 2
    items: list[Judged] = []
    failed = 0
    traces = args.output / "traces"
    try:
        traces.mkdir(parents=True)
        for number, question in enumerate(questions, start=1):
            for run in range(1, args.runs + 1):
                name = f"q{number:04}-run{run:02}.json"
                try:
                    trace = adapter.complete(question.question)
                except (OSError, RuntimeError, ValueError, http.client.HTTPException) as e:
                    failed += 1
                    print(f"{name}: no result ({e.__class__.__name__}: {e})", file=sys.stderr)
                    if not items and failed == 3:
                        print("Three failures and no result yet, so stopping.", file=sys.stderr)
                        return 1
                    continue
                export(trace, "json", traces / name, include_raw=args.include_raw)
                items.append(judge(trace, question, f"traces/{name}"))
                verdict = {True: "right", False: "wrong", None: "unknown"}
                print(f"{name}: {verdict[items[-1].result.label]}", flush=True)
    except OSError as e:
        return _cannot_write(args.output, e)
    return _write_results(args, items) or (1 if failed else 0)


def _write_results(args: argparse.Namespace, items: list[Judged]) -> int:
    try:
        write_dataset(args.output, items, include_raw=args.include_raw)
    except OSError as e:
        return _cannot_write(args.output, e)
    for g in summary(items)["groups"]:
        print(
            f"{g['model']} ({g['split']}): {g['runs']} runs, {g['right']} right, "
            f"{g['wrong']} wrong, {g['unknown']} unknown"
        )
    if not args.include_raw:
        print("No training files: they hold raw reasoning. Add --include-raw to write them.")
    return 0


def _read_all(inputs: list[Path], skip: Path | None = None) -> tuple[list[tuple[str, Trace]], int]:
    """Every readable run, and how many could not be read (each reported on stderr).

    A file with several runs gives names such as ``batch.jsonl#3``.
    """
    files: list[Path] = []
    for path in inputs:
        if path.is_dir():
            files += sorted(p for p in path.iterdir() if p.suffix.lower() in TRACE_SUFFIXES)
        elif "*" in path.name:  # Windows shells leave wildcards to the program
            files += sorted(path.parent.glob(path.name))
        else:
            files.append(path)
    if skip:  # the question file often sits next to the traces
        files = [f for f in files if f.resolve() != skip.resolve()]
    results, failed = [], 0
    for path in files:
        try:
            runs = read_series(path)
        except ParseError as e:
            failed += 1
            print(f"Cannot read trace: {e}", file=sys.stderr)
            continue
        for number, run in enumerate(runs, start=1):
            name = f"{path}#{number}" if len(runs) > 1 else str(path)
            if run.trace:
                results.append((name, run.trace))
            else:
                failed += 1
                print(f"Cannot read trace: {name}: {run.error}", file=sys.stderr)
    return results, failed


def _check(results: list[tuple[str, Trace]], model: str, transport: Transport) -> int:
    """E10: how many traces the model gave no opinion on (each reported on stderr)."""
    critic = OllamaCritic(model, transport=transport)
    critic.check()
    failed = 0
    for number, (name, trace) in enumerate(results, start=1):
        print(f"{model} reads {name} ({number}/{len(results)})", file=sys.stderr, flush=True)
        try:
            critic.accepts(trace)
            trace.check = finish(critic.examine(trace))
            trace.update_schema()
        except (CriticError, OSError, http.client.HTTPException) as e:
            failed += 1
            print(f"{name}: not checked by {model}: {e}", file=sys.stderr)
    return failed


def _analyse(args: argparse.Namespace, transport: Transport) -> int:
    """H5: signals for a batch of traces. One unreadable file does not stop the rest."""
    results, failed = _read_all(args.inputs)
    if not results and not failed:
        print("No trace files found.", file=sys.stderr)
        return 1
    if args.check_model:
        try:
            failed += _check(results, args.check_model, transport)
        except (RemoteNotAllowedError, ModelUnavailableError) as e:
            print(f"Cannot use this model: {e}", file=sys.stderr)
            return 2
    text = _FORMATS[args.format](results, args.lang)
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


def _rows(results: list[tuple[str, Trace]], lang: str) -> list[dict]:
    rows = []
    for name, trace in results:
        index = {n.id: i for i, n in enumerate(trace.nodes, start=1)}
        rows.append(
            {
                "file": name,
                "id": trace.meta.params.get("source_id"),
                "model": trace.meta.model,
                "steps": len(trace.nodes),
                "complete": is_complete(trace),
                "signals": [
                    {
                        **s.to_dict(),
                        "step": index[s.node_id] if s.node_id else None,
                        "place": _place(s, index, lang),
                        "text": describe(s, index) if lang == "nl" else message(s, index),
                    }
                    for s in find_signals(trace)
                ],
            }
        )
    return rows


def _place(signal: Signal, index: dict[str, int], lang: str) -> str:
    if lang == "nl":
        return place(signal, index)
    return f"step {index[signal.node_id]}" if signal.node_id else "answer"


def _count(number: int, noun: str) -> str:
    return f"{number or 'no'} {noun}{'' if number == 1 else 's'}"


def _as_text(results: list[tuple[str, Trace]], lang: str) -> str:
    out = []
    for r in _rows(results, lang):
        found = len(r["signals"])
        if lang == "nl":
            out.append(f"{r['file']}: {r['steps']} stappen, {found or 'geen'} signalen")
        else:
            steps, signals = _count(r["steps"], "step"), _count(found, "signal")
            out.append(f"{r['file']}: {steps}, {signals}")
        out += [f"  {s['place']}: {s['text']}" for s in r["signals"]]
    return "\n".join(out)


def _as_csv(results: list[tuple[str, Trace]], lang: str) -> str:
    """One row per signal; a trace without signals keeps one row, so none goes missing."""
    header = ["file", "model", "steps", "step", "signal", "text", "id"]
    rows = []
    for r in _rows(results, lang):
        for s in r["signals"] or [{"step": "", "kind": "", "text": ""}]:
            step = s["place"] if s["step"] is None else s["step"]
            rows.append(
                [r["file"], r["model"], r["steps"], step, str(s["kind"]), s["text"], r["id"]]
            )
    return _csv(header, rows)


def _as_json(results: list[tuple[str, Trace]], lang: str) -> str:
    return json.dumps(_rows(results, lang), ensure_ascii=False, indent=2)


def _as_jsonl(results: list[tuple[str, Trace]], lang: str) -> str:
    return "\n".join(to_analysis(trace, indent=None) for _, trace in results)


_FORMATS = {"text": _as_text, "csv": _as_csv, "json": _as_json, "jsonl": _as_jsonl}


if __name__ == "__main__":
    raise SystemExit(main())
