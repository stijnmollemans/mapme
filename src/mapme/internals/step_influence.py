"""Step influence: which earlier reasoning steps the model leaned on (spec-fase2 G5, G6; fase 6).

For a step S the context is the question plus the reasoning up to and including S, in the
model's own chat form, and the attribution target is the start of S's answer word. Every input
token is mapped back to the step (or the question) it came from, and the paths from those
tokens to the target are summed per step. Links that end elsewhere do not count. This is an
approximation of influence in the replacement model, not a proof of what the model "used".

A share does not tell whether a step helps. For that the model itself is asked again without
the step: see ``effect_of``.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from mapme.internals.graph import AttributionGraph
from mapme.trace import PROMPT_STEP, EdgeType, StepShare, Trace

SEPARATOR = "\n"
# G6 thresholds: below LOW a textual relation has little internal support; at or above HIGH
# an earlier step has strong internal influence without a textual relation.
LOW = 0.05
HIGH = 0.20
# Fase 6 L2: a step matters when leaving it out changes the odds of the answer by this factor,
# and the probability by at least this much.
ODDS_FACTOR = 2.0
MIN_CHANGE = 0.02

Effect = Literal["helps", "little", "opposes"]

# A number with at most two words behind it ("6 procent btw", "21%"): the number is the answer.
_NUMBER_AT_END = re.compile(
    r"(?<![A-Za-z0-9.,])\d+(?:[.,]\d+)*[^\w\s]{0,3}(?:\s*[^\W\d]+[^\w\s]{0,3}){0,2}\W*$"
)
_LAST_WORD = re.compile(r"\w+(?=\W*$)")
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")
_TAIL = 200  # characters of the step to look at
MAX_PATH = 1000  # links on one path; real graphs stay far below (two per layer)


@dataclass(frozen=True)
class Segment:
    start: int
    end: int
    step: str


@dataclass(frozen=True)
class ChatContext:
    text: str
    segments: list[Segment]
    target: int  # character where the explained word starts
    without: dict[str, str]  # per earlier step: the text without it; the end is the same


def answer_start(text: str) -> int:
    """Where the answer word of a step starts (L4): its closing number, else its last word."""
    offset = max(0, len(text) - _TAIL)
    tail = text[offset:]
    if m := _NUMBER_AT_END.search(tail):
        return offset + m.start()
    if m := _LAST_WORD.search(tail):
        # Chinese and Japanese have no spaces, so the "word" would be the whole sentence.
        return offset + (m.end() - 1 if _CJK.search(m.group()) else m.start())
    return max(0, len(text.rstrip()) - 1)


def chat_context(trace: Trace, node_id: str, form: str) -> ChatContext:
    """The context of ``context_for_step`` in the model's own chat form (L3)."""
    plain, segments = context_for_step(trace, node_id)
    head, rest = form.split("{question}")
    between, _ = rest.split("{thinking}")
    question = trace.prompt
    thinking = plain[len(question) + len(SEPARATOR) :]
    text = head + question + between + thinking
    start = len(head) + len(question) + len(between)
    shift = start - len(question) - len(SEPARATOR)
    moved = [Segment(len(head), len(head) + len(question), PROMPT_STEP)]
    moved += [Segment(s.start + shift, s.end + shift, s.step) for s in segments[1:]]
    own = next(s for s in moved if s.step == node_id)
    without = {}
    for s in moved[1:]:
        if s.step == node_id or s.start >= own.start:
            continue
        # Up to the next step, so the space between two steps goes along.
        end = min(o.start for o in moved[1:] if o.start > s.start)
        without[s.step] = text[: s.start] + text[end:]
    return ChatContext(text, moved, own.start + answer_start(text[own.start :]), without)


def context_for_step(trace: Trace, node_id: str) -> tuple[str, list[Segment]]:
    """Question + reasoning up to the end of ``node_id``, with the step of each char range."""
    node = next((n for n in trace.nodes if n.id == node_id), None)
    if node is None:
        raise KeyError(node_id)
    offset = len(trace.prompt) + len(SEPARATOR)
    context = trace.prompt + SEPARATOR + trace.thinking[: node.span[1]]
    segments = [Segment(0, len(trace.prompt), PROMPT_STEP)]
    for n in trace.nodes:
        if n.span[0] >= node.span[1]:
            continue
        segments.append(Segment(offset + n.span[0], offset + min(n.span[1], node.span[1]), n.id))
    return context, segments


def token_steps(tokens: list[str], context: str, segments: list[Segment]) -> list[str | None]:
    """Map token strings (in order) to steps by aligning them with the context text."""
    out: list[str | None] = []
    cursor = 0
    for tok in tokens:
        found = context.find(tok, cursor) if tok.strip() else -1
        if (
            found < 0 or len(context[cursor:found].strip()) > 8
        ):  # special tokens such as <|im_start|>
            out.append(_step_at(cursor, segments) if tok.strip() == "" else None)
            continue
        leading = len(tok) - len(tok.lstrip())  # " Maar" belongs where "Maar" starts
        out.append(_step_at(found + leading, segments))
        cursor = found + len(tok)
    return out


def _step_at(pos: int, segments: list[Segment]) -> str | None:
    for seg in segments:
        if seg.start <= pos < seg.end:
            return seg.step
    return None


def step_shares(graph: AttributionGraph, steps: list[str | None]) -> list[StepShare]:
    """Share of the paths from each step's input tokens to the answer, largest first (L1)."""
    by_node = {
        n.node_id: steps[n.ctx_idx]
        for n in graph.nodes
        if n.feature_type == "embedding" and n.ctx_idx < len(steps)
    }
    totals: dict[str, float] = {}
    for node, reach in _reach(graph).items():
        step = by_node.get(node)
        if step is not None:
            totals[step] = totals.get(step, 0.0) + reach
    total = sum(totals.values())
    if total == 0:
        return []
    shares = [StepShare(step=s, share=round(v / total, 4)) for s, v in totals.items()]
    return sorted(shares, key=lambda x: x.share, reverse=True)


def _reach(graph: AttributionGraph) -> dict[str, float]:
    """How much of the explained output each node carries, over all paths.

    The links into a node count for 1 together, by absolute weight. The walk goes back from the
    output; an attribution graph has no cycles, an imported one might, hence the bound.
    """
    incoming: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for link in graph.links:
        if link.weight:
            incoming[link.target].append((link.source, abs(link.weight)))
    logits = [n for n in graph.nodes if n.feature_type == "logit"]
    targets = [n for n in logits if n.is_target_logit] or logits
    front = {n.node_id: n.token_prob or 1.0 for n in targets}
    reach: dict[str, float] = defaultdict(float)
    for _ in range(MAX_PATH):
        after: dict[str, float] = defaultdict(float)
        for node, amount in front.items():
            sources = incoming.get(node, ())
            total = sum(w for _, w in sources)
            for source, weight in sources:
                after[source] += amount * weight / total
        front = {n: a for n, a in after.items() if a > 1e-9}
        if not front:
            break
        for node, amount in front.items():
            reach[node] += amount
    return reach


def effect_of(probability: float, without: float) -> Effect:
    """L2: does a step make the answer likelier? Compares the odds with and without it."""
    if abs(probability - without) < MIN_CHANGE:
        return "little"
    a, b = (min(max(p, 1e-9), 1 - 1e-9) for p in (probability, without))
    ratio = (b / (1 - b)) / (a / (1 - a))
    if ratio >= ODDS_FACTOR:
        return "opposes"
    return "helps" if ratio <= 1 / ODDS_FACTOR else "little"


def compare(trace: Trace, node_id: str, shares: list[StepShare]) -> list[dict[str, object]]:
    """G6: per earlier step, textual relation vs internal share, with a flag when they differ.

    ``effect`` and ``without`` come from leaving the step out (L2); None when not measured.
    """
    share = {s.step: s.share for s in shares}
    related = {e.target: e.type for e in trace.edges if e.source == node_id and e.target != node_id}
    earlier = [PROMPT_STEP]
    for n in trace.nodes:
        if n.id == node_id:
            break
        earlier.append(n.id)
    measured = trace.internals.step_effects.get(node_id) if trace.internals else None
    rows = []
    for step in earlier:
        rel: EdgeType | None = related.get(step)
        value = share.get(step, 0.0)
        flag = None
        if rel is not None and value < LOW:
            flag = "text_without_internal"
        elif rel is None and step != PROMPT_STEP and value >= HIGH:
            flag = "internal_without_text"
        without = measured.without.get(step) if measured else None
        rows.append(
            {
                "step": step,
                "share": value,
                "relation": rel.value if rel else None,
                "flag": flag,
                "effect": None if without is None else effect_of(measured.probability, without),
                "without": without,
            }
        )
    return rows
