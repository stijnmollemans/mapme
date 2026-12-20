import json
import time
from pathlib import Path

from mapme.parsers import parse_any
from mapme.segment import build_trace, segment, split
from mapme.summarise import SUMMARY_MAX, HeuristicSummariser
from mapme.trace import EdgeType, NodeType

EVAL = json.loads((Path(__file__).parent / "eval" / "labelled.json").read_text(encoding="utf-8"))
MIN_TYPE_ACCURACY = 0.8


def test_spans_are_exact_and_cover_all_text():
    text = "  The user asks X.\n\nWait, no. Let me check: fine.\n\n\nSo X.  "
    segs = split(text)
    assert [text[s.start : s.end] for s in segs] == [s.text for s in segs]
    assert "".join(s.text for s in segs).replace(" ", "") == text.replace(" ", "").replace("\n", "")


def test_splits_on_markers_inside_paragraph():
    texts = [s.text for s in split("2+2=4. Wait, sure? Let me check: yes. So 4.")]
    assert texts == ["2+2=4.", "Wait, sure?", "Let me check: yes.", "So 4."]


def test_relations():
    nodes, edges = segment(
        "A is 1.\n\nWait, A is 2.\n\nLet me check: 2.\n\nAlternatively, B.\n\nSo 2."
    )
    rel = {(e.source, e.type, e.target) for e in edges}
    assert ("n2", EdgeType.CORRECTS, "n1") in rel
    assert ("n3", EdgeType.REFERS_TO, "n2") in rel
    assert ("n4", EdgeType.ALTERNATIVE_TO, "n3") in rel
    assert ("n5", EdgeType.FOLLOWS_FROM, "n4") in rel
    assert len(edges) == len(nodes) - 1


def test_empty_reasoning_gives_empty_graph():
    assert segment("") == ([], [])
    assert segment("   \n\n ") == ([], [])


def test_summary_is_short_and_never_full_long_text():
    long = "This is the first sentence. " + "More detail. " * 50
    summarise = HeuristicSummariser()
    assert summarise(long) == ("This is the first sentence.", "heuristic")
    assert len(summarise("x" * 500)[0]) == SUMMARY_MAX


def test_build_trace_from_fixture_round_trips():
    raw = parse_any((Path(__file__).parent / "fixtures" / "deepseek_r1_tags.txt").read_text())
    trace = build_trace(raw, prompt="17+25?", adapter="import")
    assert trace.meta.params["source_format"] == "think_tags"
    assert trace.nodes and trace.answer == "The answer is **42**."
    assert type(trace).from_json(trace.to_json(include_raw=True)) == trace


def test_eval_set_accuracy():
    correct = total = 0
    report = []
    for case in EVAL["traces"]:
        got = [n.type.value for n in segment(case["thinking"])[0]]
        assert len(got) == len(case["expected"]), (case["id"], got)
        hits = sum(g == e for g, e in zip(got, case["expected"], strict=True))
        correct += hits
        total += len(got)
        report.append(f"{case['id']}: {hits}/{len(got)}")
    accuracy = correct / total
    print(f"segmentation type accuracy {accuracy:.0%} ({'; '.join(report)})")
    assert accuracy >= MIN_TYPE_ACCURACY


def test_performance_5000_tokens_under_one_second():
    para = "Compute the value step by step, which takes some words. Wait, check again. So done.\n\n"
    text = para * 300  # roughly 5,000 tokens
    t0 = time.perf_counter()
    nodes, _ = segment(text)
    assert time.perf_counter() - t0 < 1.0
    assert all(n.type in NodeType for n in nodes)
