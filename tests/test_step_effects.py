"""Spec-fase6: influence weighted towards the answer, and whether a step helps or opposes it."""

import csv
import io
import json

import pytest
from fastapi.testclient import TestClient

from mapme import Node, NodeType, Trace, TraceMeta
from mapme.export import to_csv
from mapme.internals import attribute as attribution
from mapme.internals import registry, step_influence
from mapme.internals.graph import AttributionGraph
from mapme.report import to_markdown, to_pdf
from mapme.server import TraceStore, create_app
from mapme.trace import PROMPT_STEP, Internals, StepEffect, StepShare

PROMPT = "Btw op een boek?"
STEPS = ["Eerst 21 procent.", "Boeken zijn leuk.", "Maar het is 6 procent.", "Dus 6 procent."]
THINKING = " ".join(STEPS)
QWEN = registry.get("qwen3-0.6b")


def make_trace(internals: Internals | None = None) -> Trace:
    nodes, pos = [], 0
    kinds = [NodeType.ASSUMPTION, NodeType.TANGENT, NodeType.CORRECTION, NodeType.CONCLUSION]
    for i, (kind, text) in enumerate(zip(kinds, STEPS, strict=True), start=1):
        nodes.append(Node(id=f"n{i}", type=kind, span=(pos, pos + len(text)), summary=f"s{i}"))
        pos += len(text) + 1
    return Trace(
        meta=TraceMeta(model="qwen3:0.6b", adapter="ollama"),
        prompt=PROMPT, thinking=THINKING, answer="6", nodes=nodes, internals=internals,
    )  # fmt: skip


EFFECT = StepEffect(probability=0.15, without={"n1": 0.94, "n2": 0.18, "n3": 0.0003})
SHARES = [StepShare(step="n3", share=0.5), StepShare(step="n1", share=0.3),
          StepShare(step=PROMPT_STEP, share=0.15), StepShare(step="n2", share=0.05)]  # fmt: skip


def with_effects() -> Trace:
    return make_trace(Internals(step_influence={"n4": SHARES}, step_effects={"n4": EFFECT}))


def graph(links: list[tuple[str, str, float]]) -> AttributionGraph:
    def node(i: str, kind: str, pos: int) -> dict:
        return {"node_id": i, "feature": 0, "layer": "0", "ctx_idx": pos, "feature_type": kind,
                "jsNodeId": i, "is_target_logit": kind == "logit"}  # fmt: skip

    return AttributionGraph.model_validate({
        "metadata": {"slug": "s", "scan": "x", "prompt_tokens": ["a", "b"], "prompt": "ab"},
        "nodes": [node("a", "embedding", 0), node("b", "embedding", 1),
                  node("dead", "cross layer transcoder", 1),
                  node("mid", "cross layer transcoder", 1), node("out", "logit", 1)],
        "links": [{"source": s, "target": t, "weight": w} for s, t, w in links],
    })  # fmt: skip


def shares_of(links) -> dict[str, float]:
    return {s.step: s.share for s in step_influence.step_shares(graph(links), ["n1", "n2"])}


# --- L1 -------------------------------------------------------------------------------------


def test_links_that_do_not_reach_the_answer_do_not_count():
    assert shares_of([("a", "dead", 9), ("a", "out", 1), ("b", "out", 3)]) == {
        "n1": 0.25, "n2": 0.75}  # fmt: skip


def test_paths_are_followed_through_features_and_normalised_per_node():
    # mid passes on half of the answer; within mid, a has 1 of 4 parts (the sign does not matter)
    links = [("a", "mid", 100), ("b", "mid", -300), ("mid", "out", 1), ("b", "out", 1)]
    assert shares_of(links) == {"n1": 0.125, "n2": 0.875}


def test_no_path_to_the_answer_gives_no_shares():
    assert shares_of([("a", "dead", 9)]) == {}


def test_a_cycle_in_an_imported_graph_ends():
    links = [("mid", "dead", 1), ("dead", "mid", 1), ("a", "mid", 1), ("mid", "out", 1)]
    assert shares_of(links) == {"n1": 1.0}


# --- L2 -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "with_step,without,expected",
    [
        (0.15, 0.94, "opposes"),  # the rejected guess
        (0.15, 0.18, "little"),  # the distractor
        (0.15, 0.0003, "helps"),  # the correction
        (0.998, 0.999, "little"),  # odds double, but the difference means nothing
        (0.0, 0.0, "little"),
        (1.0, 1.0, "little"),
        (1.0, 0.0, "helps"),
    ],
)
def test_effect_compares_the_odds_with_and_without_the_step(with_step, without, expected):
    assert step_influence.effect_of(with_step, without) == expected


def test_comparison_shows_the_effect_next_to_the_share():
    rows = {r["step"]: r for r in step_influence.compare(with_effects(), "n4", SHARES)}
    assert [rows[s]["effect"] for s in ("n1", "n2", "n3")] == ["opposes", "little", "helps"]
    assert rows["n1"]["without"] == 0.94
    assert rows[PROMPT_STEP]["effect"] is None


# --- L3, L4 ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text,word",
    [
        ("Dus de hoofdstad van België is Brussel", "Brussel"),
        ("Dus de hoofdstad is **Brussel**.", "Brussel"),
        ("Dus op brood betaal je 6", "6"),
        ("Dus op brood betaal je 6 procent btw.", "6 procent btw."),
        ("So the total is $1,250.50.", "1,250.50."),
        ("Dus 21%.", "21%."),
        ("In 2024 was dat de hoofdstad van Frankrijk", "Frankrijk"),
        ("所以答案是24", "24"),
        ("所以答案是北京", "京"),
        ("...", "."),
    ],
)
def test_the_answer_word_is_found(text, word):
    assert text[step_influence.answer_start(text) :].rstrip("*.") == word.rstrip("*.")


def test_chat_context_marks_steps_target_and_variants():
    c = step_influence.chat_context(make_trace(), "n4", QWEN.chat_form)
    assert c.text == (
        f"<|im_start|>user\n{PROMPT}<|im_end|>\n<|im_start|>assistant\n<think>\n{THINKING}"
    )
    ranges = {s.step: c.text[s.start : s.end] for s in c.segments}
    assert ranges == {PROMPT_STEP: PROMPT, **{f"n{i}": t for i, t in enumerate(STEPS, 1)}}
    assert c.text[c.target :] == "6 procent."
    assert list(c.without) == ["n1", "n2", "n3"]
    assert c.without["n1"].endswith("<think>\n" + " ".join(STEPS[1:]))
    assert STEPS[1] not in c.without["n2"] and STEPS[0] in c.without["n2"]


def test_role_names_in_the_chat_form_are_not_mistaken_for_the_question():
    trace = make_trace()
    trace.prompt = "A user asks"
    c = step_influence.chat_context(trace, "n1", QWEN.chat_form)
    tokens = ["<|im_start|>", "user", "\n", "A", " user", " asks", "<|im_end|>", "\n"]
    steps = step_influence.token_steps(tokens, c.text, c.segments)
    assert steps == [None, None, None, PROMPT_STEP, PROMPT_STEP, PROMPT_STEP, None, None]


@pytest.mark.parametrize("model", registry.MODELS, ids=lambda m: m.id)
def test_every_model_has_a_chat_form_that_starts_with_a_special_token(model):
    """circuit-tracer then adds nothing itself; it would put an end-of-message token in front."""
    assert model.chat_form.startswith("<|")
    assert model.chat_form.index("{question}") < model.chat_form.index("{thinking}")
    assert "chat_form" not in model.to_dict()


# --- L5, data model and exports --------------------------------------------------------------


def test_schema_4_only_when_there_are_effects():
    new = with_effects()
    assert new.schema_ == "mapme.trace/4"
    again = Trace.from_json(new.to_json(include_raw=True))
    assert again.internals.step_effects["n4"] == EFFECT
    old = make_trace(Internals(step_influence={"n4": SHARES}))
    assert old.schema_ == "mapme.trace/2"
    assert "step_effects" not in old.to_json()  # older versions refuse unknown fields


def test_effects_of_unknown_steps_are_refused():
    with pytest.raises(ValueError):
        make_trace(Internals(step_effects={"n9": EFFECT}))
    with pytest.raises(ValueError):
        make_trace(Internals(step_effects={"n4": StepEffect(probability=1, without={"n9": 0})}))


def test_reports_name_the_effect_and_mark_the_old_weighting():
    md = to_markdown(with_effects())
    assert "| 4 | stap 1 | 30% | intern sterk, niet in de tekst; werkt tegen (15% → 94%) |" in md
    assert "| 4 | stap 3 | 50% | intern sterk, niet in de tekst; helpt (15% → 0%) |" in md
    assert "| 4 | stap 2 | 5% | weinig effect (15% → 18%) |" in md
    assert "oude weging" not in md
    old = make_trace(Internals(step_influence={"n4": SHARES}))
    assert "Stap 4 is berekend met de oude weging" in to_markdown(old)
    assert to_pdf(with_effects()) and to_pdf(old)


def test_csv_has_the_effects():
    rows = list(csv.reader(io.StringIO(to_csv(with_effects())["step_effects.csv"])))
    assert rows[0] == ["step", "left_out", "probability", "probability_without", "effect"]
    assert rows[1] == ["n4", "n1", "0.15", "0.94", "opposes"]
    assert "step_effects.csv" not in to_csv(make_trace(Internals(step_influence={"n4": SHARES})))


def test_endpoint_uses_the_chat_form_and_stores_the_effects(monkeypatch):
    monkeypatch.setattr(registry, "extra_installed", lambda: True)
    seen = {}

    def compute(opts, progress, cancel):
        seen["opts"] = opts
        item = attribution.to_internal_graph(
            graph([("a", "out", 1)]).model_dump(mode="json"), opts.step_id
        )
        item.set_effect(EFFECT)
        return item

    monkeypatch.setattr(attribution, "compute", compute)
    client = TestClient(create_app(TraceStore()), base_url="http://localhost")
    text = make_trace().to_json(include_raw=True)
    tid = client.post("/api/import", json={"text": text}).json()["id"]
    r = client.post(
        "/api/internals/step-influence",
        json={"trace_id": tid, "node_id": "n4", "model_id": "qwen3-0.6b", "confirm_download": True},
    )
    opts = seen["opts"]
    assert opts.prompt.startswith("<|im_start|>user\n") and opts.prompt.endswith("Dus 6 procent.")
    assert opts.prompt[opts.target_char :] == "6 procent."
    assert list(opts.without) == ["n1", "n2", "n3"]
    body = json.loads(r.text.strip().split("\n\n")[-1].split("\n")[1][6:])
    assert body["trace"]["schema"] == "mapme.trace/4"
    assert body["trace"]["internals"]["step_effects"]["n4"]["without"]["n1"] == 0.94
    assert body["comparison"][1]["effect"] == "opposes"
    assert STEPS[0] not in r.text  # N3
