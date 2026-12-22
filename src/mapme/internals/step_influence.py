"""Step influence: which earlier reasoning steps the model leaned on (spec-fase2 G5, G6).

For a step S the context is the question plus the reasoning up to and including S, and the
attribution target is S's last token. Every input token is mapped back to the step (or the
question) it came from, and the absolute weight of the links leaving those input tokens is
summed per step. This is an approximation of influence in the replacement model, not a
proof of what the model "used".
"""

from __future__ import annotations

from dataclasses import dataclass

from mapme.internals.graph import AttributionGraph
from mapme.trace import PROMPT_STEP, EdgeType, StepShare, Trace

SEPARATOR = "\n"
# G6 thresholds: below LOW a textual relation has little internal support; at or above HIGH
# an earlier step has strong internal influence without a textual relation.
LOW = 0.05
HIGH = 0.20


@dataclass(frozen=True)
class Segment:
    start: int
    end: int
    step: str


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
    """Share of absolute link weight leaving each step's input tokens, largest first."""
    by_node = {
        n.node_id: steps[n.ctx_idx]
        for n in graph.nodes
        if n.feature_type == "embedding" and n.ctx_idx < len(steps)
    }
    totals: dict[str, float] = {}
    for link in graph.links:
        step = by_node.get(link.source)
        if step is not None:
            totals[step] = totals.get(step, 0.0) + abs(link.weight)
    total = sum(totals.values())
    if total == 0:
        return []
    shares = [StepShare(step=s, share=round(v / total, 4)) for s, v in totals.items()]
    return sorted(shares, key=lambda x: x.share, reverse=True)


def compare(trace: Trace, node_id: str, shares: list[StepShare]) -> list[dict[str, object]]:
    """G6: per earlier step, textual relation vs internal share, with a flag when they differ."""
    share = {s.step: s.share for s in shares}
    related = {e.target: e.type for e in trace.edges if e.source == node_id and e.target != node_id}
    earlier = [PROMPT_STEP]
    for n in trace.nodes:
        if n.id == node_id:
            break
        earlier.append(n.id)
    rows = []
    for step in earlier:
        rel: EdgeType | None = related.get(step)
        value = share.get(step, 0.0)
        flag = None
        if rel is not None and value < LOW:
            flag = "text_without_internal"
        elif rel is None and step != PROMPT_STEP and value >= HIGH:
            flag = "internal_without_text"
        rows.append(
            {"step": step, "share": value, "relation": rel.value if rel else None, "flag": flag}
        )
    return rows
