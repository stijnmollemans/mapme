"""Simulated product-owner tests for phase 2 (acceptance-report-fase2, SC1, SC4, labels).

These run only in the "PO simulation" workflow on a GitHub CPU runner. They stand in for the
product owner's own tests until those are done on his computer; results are marked as
SIMULATED in the report. Each test prints one ``MAPME-SIM <json>`` line for the report.
"""

import json
import os
import sys
import threading
import time

import pytest

from mapme import Edge, EdgeType, Node, NodeType, Trace, TraceMeta
from mapme.internals import attribute as attribution
from mapme.internals import labels, registry, step_influence
from mapme.net import http_transport
from mapme.trace import PROMPT_STEP

SIM = os.environ.get("MAPME_PO_SIM", "")
MODEL = os.environ.get("MAPME_PO_MODEL", "qwen3-1.7b")
MIN_AVAILABLE_MB = 800  # stop before the runner itself starves (its logs would be lost)
TIME_BUDGET_S = int(os.environ.get("MAPME_PO_BUDGET", "2700"))


def _meminfo() -> dict[str, int]:
    with open("/proc/meminfo") as f:
        return {k: int(v.split()[0]) // 1024 for k, v in (line.split(":", 1) for line in f)}


def _rss_mb() -> int:
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) // 1024
    return 0


def _watchdog() -> None:
    start, peak = time.monotonic(), 0
    while True:
        info, rss = _meminfo(), _rss_mb()
        peak = max(peak, rss)
        elapsed = round(time.monotonic() - start)
        print(
            f"MEM t={elapsed}s rss={rss}MB peak={peak}MB avail={info['MemAvailable']}MB",
            file=sys.stderr,
            flush=True,
        )
        reason = None
        if info["MemAvailable"] < MIN_AVAILABLE_MB:
            reason = "out_of_memory"
        elif elapsed > TIME_BUDGET_S:
            reason = "time_budget"
        if reason:
            emit(
                "abort", reason=reason, seconds=elapsed, peak_rss_mb=peak, total_mb=info["MemTotal"]
            )
            os._exit(3)
        time.sleep(10)


if SIM in {"sc1", "sc4"} and sys.platform == "linux":
    threading.Thread(target=_watchdog, daemon=True).start()


def probability(item) -> float | None:
    """Model probability of the explained token, from its logit node."""
    for n in item.graph.nodes:
        if n.feature_type == "logit" and n.is_target_logit:
            return n.token_prob
    return None


def emit(kind: str, **data: object) -> None:
    print(
        "MAPME-SIM",
        json.dumps({"kind": kind, "model": MODEL, **data}, ensure_ascii=False),
        flush=True,
    )


# --- SC1: run time of one attribution graph ------------------------------------------------


@pytest.fixture
def backend(monkeypatch):
    """Experiment: load through another circuit-tracer backend (MAPME_PO_BACKEND)."""
    name = os.environ.get("MAPME_PO_BACKEND", "transformerlens")
    if name != "transformerlens":
        import circuit_tracer

        original = circuit_tracer.ReplacementModel.from_pretrained

        def from_pretrained(*args, **kwargs):
            return original(*args, backend=name, **kwargs)

        monkeypatch.setattr(circuit_tracer.ReplacementModel, "from_pretrained", from_pretrained)
    return name


@pytest.mark.skipif(SIM != "sc1", reason="PO simulation workflow only")
def test_sc1_runtime(backend):
    stages: list[tuple[str, float]] = []
    start = time.monotonic()
    item = attribution.compute(
        attribution.RunOptions(MODEL, "De hoofdstad van België is", max_feature_nodes=256),
        progress=lambda stage: stages.append((stage, round(time.monotonic() - start, 1))),
    )
    first = round(time.monotonic() - start, 1)
    start = time.monotonic()
    again = attribution.compute(
        attribution.RunOptions(MODEL, "Het btw-tarief op brood in België is", max_feature_nodes=256)
    )
    second = round(time.monotonic() - start, 1)
    emit(
        "sc1",
        backend=backend,
        first_run_s=first,
        second_run_s=second,
        stages=stages,
        target=item.target.token,
        probability=probability(item),
        unexplained=item.unexplained,
        nodes=len(item.graph.nodes),
        links=len(item.graph.links),
        second_target=again.target.token,
    )
    assert item.graph.links and again.graph.links


# --- SC4: is the internal influence per step sensible? -------------------------------------

# Each case: question, steps (type, text), the step explained, the steps the text relies on
# (edges) and one distractor that is irrelevant to the conclusion.
CASES = {
    "hoofdstad": (
        "Wat is de hoofdstad van België?",
        [
            ("assumption", "België is een land in Europa."),
            ("tangent", "Parijs is de hoofdstad van Frankrijk."),
            ("derivation", "De Belgische regering zetelt in Brussel."),
            ("conclusion", "Dus de hoofdstad van België is Brussel"),
        ],
        ["n3"],
        "n2",
    ),
    "btw_brood": (
        "Hoeveel btw betaal je op brood in België?",
        [
            ("assumption", "Brood is een basisvoedingsmiddel."),
            ("tangent", "Het weer is vandaag zonnig."),
            ("derivation", "Basisvoeding valt onder het verlaagde tarief van 6 procent."),
            ("conclusion", "Dus op brood betaal je 6"),
        ],
        ["n1", "n3"],
        "n2",
    ),
    "eieren": (
        "Hoeveel eieren zitten er in twee dozen van twaalf?",
        [
            ("assumption", "Een doos bevat 12 eieren."),
            ("tangent", "De winkel opent om negen uur."),
            ("derivation", "Twee dozen is twee keer 12."),
            ("conclusion", "Dus samen zijn het 24"),
        ],
        ["n1", "n3"],
        "n2",
    ),
    "correctie": (
        "Welk btw-tarief geldt voor een papieren boek in België?",
        [
            ("assumption", "Ik denk eerst aan het normale tarief van 21 procent."),
            ("tangent", "Boeken worden vaak als cadeau gekocht."),
            ("correction", "Maar boeken vallen onder het verlaagde tarief van 6 procent."),
            ("conclusion", "Dus voor een papieren boek geldt 6"),
        ],
        ["n3"],
        "n2",
    ),
    "eiffel_en": (
        "In which country is the Eiffel Tower?",
        [
            ("assumption", "Paris is a city in France."),
            ("tangent", "Cats like to eat fish."),
            ("derivation", "The Eiffel Tower stands in Paris."),
            ("conclusion", "So the Eiffel Tower is in France"),
        ],
        ["n1", "n3"],
        "n2",
    ),
}


def make_trace(question: str, steps: list[tuple[str, str]], relies_on: list[str]) -> Trace:
    thinking = " ".join(text for _, text in steps)
    nodes, pos = [], 0
    for i, (kind, text) in enumerate(steps, start=1):
        nodes.append(
            Node(id=f"n{i}", type=NodeType(kind), span=(pos, pos + len(text)), summary=text)
        )
        pos += len(text) + 1
    last = f"n{len(steps)}"
    edges = [Edge(source=last, target=t, type=EdgeType.FOLLOWS_FROM) for t in relies_on]
    return Trace(
        meta=TraceMeta(model=MODEL, adapter="po-simulation"),
        prompt=question,
        thinking=thinking,
        answer=steps[-1][1],
        nodes=nodes,
        edges=edges,
    )


@pytest.mark.skipif(SIM != "sc4", reason="PO simulation workflow only")
def test_sc4_step_influence():
    name = os.environ["MAPME_PO_CASE"]
    question, steps, relies_on, distractor = CASES[name]
    trace = make_trace(question, steps, relies_on)
    last = trace.nodes[-1].id
    context, segments = step_influence.context_for_step(trace, last)
    start = time.monotonic()
    item = attribution.compute(
        attribution.RunOptions(
            MODEL, context, target_last_token=True, step_id=last, max_feature_nodes=512
        )
    )
    tokens = item.graph.metadata.prompt_tokens
    shares = step_influence.step_shares(
        item.graph, step_influence.token_steps(tokens, context, segments)
    )
    rows = step_influence.compare(trace, last, shares)
    by_step = {r["step"]: r["share"] for r in rows}
    relied = sum(by_step.get(s, 0.0) for s in relies_on) / len(relies_on)
    emit(
        "sc4",
        case=name,
        seconds=round(time.monotonic() - start, 1),
        target=item.target.token,
        probability=probability(item),
        unexplained=item.unexplained,
        rows=rows,
        self_share=next((s.share for s in shares if s.step == last), 0.0),
        relied_mean=relied,
        distractor=by_step.get(distractor, 0.0),
        prompt_share=by_step.get(PROMPT_STEP, 0.0),
    )
    assert rows


# --- Neuronpedia labels for Qwen3-4B --------------------------------------------------------


@pytest.mark.skipif(SIM != "labels", reason="PO simulation workflow only")
def test_neuronpedia_labels_qwen3_4b():
    """Only model id, layer and feature index are sent (M4); no prompt is involved here."""
    model = registry.get("qwen3-4b")
    refs = [(str(layer), index) for layer in (0, 8, 16, 24, 32) for index in (0, 1, 2, 3)]
    url = labels.url_for(model, *refs[1])
    raw = b"".join(http_transport("GET", url, None, {"Accept": "application/json"}, 20))
    data = json.loads(raw)
    found = labels.fetch_labels(model, refs, http_transport, timeout=20)
    emit(
        "labels",
        example_url=url,
        top_level_keys=sorted(data)[:40] if isinstance(data, dict) else type(data).__name__,
        explanation_keys=sorted((data.get("explanations") or [{}])[0])
        if isinstance(data, dict) and data.get("explanations")
        else [],
        asked=len(refs),
        labelled=len(found),
        examples=dict(list(found.items())[:8]),
    )
    assert found, "no labels returned: mapping or JSON field is wrong"
