"""Heuristic segmentation of reasoning text into typed steps and relations (spec §5, F4, F5).

Offline and fast: splits on blank lines and on discourse markers ("Wait", "Alternatively",
"Let me check", ...) in English, Dutch, French and Chinese, then types each step and links it to
earlier steps. Every node keeps exact character offsets into the original reasoning text.

Edge direction: ``source <type> target`` reads as a sentence, with ``source`` the later step,
e.g. "n3 corrects n2" or "n2 follows_from n1".
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from mapme.parsers import RawTrace
from mapme.summarise import HeuristicSummariser, Summariser
from mapme.trace import Edge, EdgeType, Node, NodeType, Trace, TraceMeta

_MARKERS: dict[NodeType, tuple[str, ...]] = {
    NodeType.CORRECTION: (
        r"wait",
        r"but wait",
        r"hold on",
        r"actually",
        r"hmm,? no",
        r"no,? that'?s (?:wrong|not)",
        r"oops",
        r"i made a mistake",
        r"wacht",
        r"eigenlijk",
        r"nee,? dat klopt niet",
        r"maar wacht",
        r"wacht even",
        r"nee,? wacht",
        r"dat klopt niet",
        r"dat is fout",
        r"(?:mais |non,? )?attend(?:s(?= ?[,.!…:])|ez)",
        r"en fait",
        r"non,? (?:ce n['’]est pas|c['’]est faux)",
        r"ce n['’]est pas (?:correct|juste|exact)",
        r"c['’]est (?:faux|incorrect)",
        r"je me suis trompée?",
        r"等等",
        r"不对",
    ),
    NodeType.CHECK: (
        r"let me (?:double-)?check",
        r"let me verify",
        r"double-check",
        r"check:",
        r"verify",
        r"to confirm",
        r"laat me (?:dat )?(?:nog eens )?controleren",
        r"controle:",
        r"laat me (?:dat )?(?:nog eens )?(?:nakijken|nagaan|checken|narekenen)",
        r"even (?:nakijken|controleren|checken|narekenen)",
        r"(?:ter )?controle",
        r"(?:re)?vérifi(?:ons|er)",
        r"vérification",
        r"(?:je (?:dois|vais)|il faut|laisse(?:z)?-moi) (?:re)?vérifier",
        r"验证",
        r"检查",
    ),
    NodeType.TANGENT: (
        r"alternatively",
        r"another (?:approach|way|option)",
        r"or maybe",
        r"on the other hand",
        r"anderzijds",
        r"een andere manier",
        r"een (?:alternatieve|andere) (?:lezing|interpretatie|aanpak|benadering|mogelijkheid)",
        r"alternatief",
        r"aan de andere kant",
        r"of misschien",
        r"une autre (?:approche|manière|façon|méthode|interprétation|lecture|possibilité|option)",
        r"d['’]un autre côté",
        r"ou (?:bien|peut-être)",
        r"alternativement",
        r"或者",
        r"另一种",
    ),
    NodeType.ASSUMPTION: (
        r"assume",
        r"assuming",
        r"suppose",
        r"let'?s say",
        r"probably",
        r"i think",
        r"veronderstel",
        r"stel dat",
        r"aannemen",
        r"waarschijnlijk",
        r"ik ga ervan uit",
        r"ik neem aan",
        r"supposons",
        r"je suppose",
        r"en supposant",
        r"admettons",
        r"probablement",
        r"je pense que",
        r"假设",
    ),
    NodeType.CONCLUSION: (
        r"so,? the (?:final )?answer",
        r"therefore",
        r"thus",
        r"in conclusion",
        r"final answer",
        # "So far …", "So let me …", "Dus eerst …" announce work, they do not conclude.
        r"so (?!(?:far|that|long|let|we need|i need|we have to|i have to|first|now|if|how|what)\b)",
        r"dus(?! (?:eerst|laat|als|ik moet|we moeten|nu)\b)",
        r"conclusie",
        r"kortom",
        r"samengevat",
        r"het antwoord is",
        r"donc(?! (?:d['’]abord|je dois|il faut|nous devons|on doit|si|maintenant|voyons)\b)",
        r"par conséquent",
        r"en (?:conclusion|résumé)",
        r"la réponse (?:finale )?est",
        r"所以",
        r"因此",
    ),
    NodeType.REPHRASE: (
        r"the user (?:wants|asks|is asking)",
        r"the question (?:is|asks)",
        r"okay,? (?:so )?the",
        r"de gebruiker (?:vraagt|wil)",
        r"de vraag is",
        r"l['’]utilisat(?:eur|rice) (?:demande|veut|souhaite)",
        r"la question est",
        r"on (?:me )?demande",
        r"用户",
    ),
}


_CJK = re.compile(r"[\u3040-\u9fff]")


def _alt(patterns: Iterable[str]) -> str:
    """Alternation with a word boundary after Latin-script markers (CJK has no word boundaries)."""
    return "|".join(p if _CJK.search(p) else p + r"\b" for p in patterns)


_COMPILED = {t: re.compile(r"^\s*(?:" + _alt(p) + ")", re.I) for t, p in _MARKERS.items()}
_ANYWHERE = {
    NodeType.CHECK: re.compile(r"\b(?:double-check|verify|controleren|vérifier)\b", re.I),
    NodeType.ASSUMPTION: re.compile(
        r"\b(?:assume|assuming|suppose|veronderstel|supposons)\b", re.I
    ),
}
# A step that discards an earlier step or option ("that doesn't work") rejects it (F5).
_REJECT_MARKERS = (
    r"(?:no,? )?that (?:doesn'?t|does not|won'?t|will not|can'?t|cannot) (?:work|be)",
    r"that'?s not (?:it|possible|right either)",
    r"(?:let'?s |we can |i can )?rule (?:that|this|it) out",
    r"(?:scrap|discard|drop) that",
    r"(?:nee,? )?dat (?:werkt|kan) niet",
    r"dat (?:valt af|vervalt|gaat niet op)",
    r"die (?:optie|mogelijkheid|lezing) valt af",
    r"dat sluit ik uit",
    r"(?:non,? )?(?:ça|cela) ne (?:marche|fonctionne|va|convient) pas",
    r"c['’]est impossible",
    r"on peut (?:exclure|écarter) (?:ça|cela|cette (?:option|possibilité|lecture))",
    r"这不行",
    r"排除",
)
_REJECTS = re.compile(r"^\s*(?:" + _alt(_REJECT_MARKERS) + ")", re.I)

# Sentence starts that open a new step inside a paragraph.
_SPLIT_STARTERS = (
    r"wait",
    r"but wait",
    r"hold on",
    r"actually",
    r"alternatively",
    r"let me (?:double-)?check",
    r"let me verify",
    r"hmm",
    r"so",
    r"thus",
    r"hence",
    r"therefore",
    r"wacht",
    r"eigenlijk",
    r"anderzijds",
    r"laat me",
    r"dus",
    r"that (?:doesn'?t|does not|won'?t|can'?t|cannot) (?:work|be)",
    r"dat (?:werkt|kan) niet",
    r"dat valt af",
    r"maar wacht",
    r"nee,? wacht",
    r"een (?:alternatieve|andere) (?:lezing|interpretatie|aanpak)",
    r"aan de andere kant",
    r"of misschien",
    r"even (?:nakijken|controleren)",
    r"kortom",
    r"samengevat",
    r"(?:mais |non,? )?attend(?:s(?= ?[,.!…:])|ez)",
    r"en fait",
    r"donc",
    r"par conséquent",
    r"(?:re)?vérifions",
    r"(?:je (?:dois|vais)|il faut|laisse(?:z)?-moi) (?:re)?vérifier",
    r"(?:ça|cela) ne (?:marche|fonctionne|va|convient) pas",
    r"d['’]un autre côté",
    r"une autre (?:approche|manière|façon|méthode|interprétation|lecture)",
    r"ou peut-être",
    r"en résumé",
    r"等等",
    r"或者",
    r"所以",
    r"验证",
    r"检查",
    r"这不行",
    r"排除",
    r"首先",
)
_SPLIT_BEFORE = re.compile(r"(?<=[.!?。！？])\s*(?=(?:" + _alt(_SPLIT_STARTERS) + "))", re.I)


@dataclass(frozen=True)
class Segment:
    start: int
    end: int
    text: str


def split(thinking: str) -> list[Segment]:
    """Split reasoning into segments with exact [start, end) offsets, whitespace trimmed."""
    segments: list[Segment] = []
    for p_start, p_end in _paragraphs(thinking):
        cuts = (
            [p_start]
            + [p_start + m.end() for m in _SPLIT_BEFORE.finditer(thinking[p_start:p_end])]
            + [p_end]
        )
        for a, b in zip(cuts, cuts[1:], strict=False):
            seg = _trim(thinking, a, b)
            if seg:
                segments.append(seg)
    return segments


def classify(text: str, *, index: int, total: int) -> NodeType:
    if rejects(text):
        return NodeType.CORRECTION
    for node_type in (
        NodeType.CORRECTION,
        NodeType.CHECK,
        NodeType.TANGENT,
        NodeType.REPHRASE,
        NodeType.CONCLUSION,
        NodeType.ASSUMPTION,
    ):
        if _COMPILED[node_type].search(text):
            if node_type is NodeType.REPHRASE and index > 1:
                break
            return node_type
    for node_type, pattern in _ANYWHERE.items():
        if pattern.search(text):
            return node_type
    if total > 1 and index == total - 1:
        return NodeType.CONCLUSION
    return NodeType.DERIVATION


def segment(thinking: str, summariser: Summariser | None = None) -> tuple[list[Node], list[Edge]]:
    summarise = summariser or HeuristicSummariser()
    segs = split(thinking)
    nodes = []
    for i, s in enumerate(segs):
        summary, source = summarise(s.text)
        nodes.append(
            Node(
                id=f"n{i + 1}",
                type=classify(s.text, index=i, total=len(segs)),
                span=(s.start, s.end),
                summary=summary,
                summary_source=source,
            )
        )
    return nodes, list(_link(nodes, [s.text for s in segs]))


def build_trace(
    raw: RawTrace,
    *,
    prompt: str,
    adapter: str,
    model: str | None = None,
    params: dict | None = None,
    remote: bool = False,
    summariser: Summariser | None = None,
) -> Trace:
    nodes, edges = segment(raw.thinking, summariser)
    meta = TraceMeta(
        model=model or raw.model or "unknown",
        adapter=adapter,
        params={**(params or {}), "source_format": raw.source_format},
        remote=remote,
    )
    return Trace(
        meta=meta, prompt=prompt, thinking=raw.thinking, answer=raw.answer, nodes=nodes, edges=edges
    )


def rejects(text: str) -> bool:
    """True when a step discards the previous step or option (F5 "verwerpt")."""
    return bool(_REJECTS.search(text))


def _link(nodes: list[Node], texts: list[str]) -> Iterable[Edge]:
    mainline: Node | None = None  # last step that is not a tangent
    for i, (prev, node) in enumerate(zip(nodes, nodes[1:], strict=False), start=1):
        if prev.type is not NodeType.TANGENT:
            mainline = prev
        if rejects(texts[i]):
            yield Edge(source=node.id, target=prev.id, type=EdgeType.REJECTS)
        elif node.type is NodeType.CORRECTION:
            yield Edge(source=node.id, target=prev.id, type=EdgeType.CORRECTS)
        elif node.type is NodeType.TANGENT:
            yield Edge(source=node.id, target=(mainline or prev).id, type=EdgeType.ALTERNATIVE_TO)
        elif node.type is NodeType.CHECK:
            yield Edge(source=node.id, target=prev.id, type=EdgeType.REFERS_TO)
        else:
            yield Edge(source=node.id, target=prev.id, type=EdgeType.FOLLOWS_FROM)


def _paragraphs(text: str) -> Iterable[tuple[int, int]]:
    start = 0
    for m in re.finditer(r"\n\s*\n", text):
        yield start, m.start()
        start = m.end()
    yield start, len(text)


def _trim(text: str, a: int, b: int) -> Segment | None:
    chunk = text[a:b]
    lead = len(chunk) - len(chunk.lstrip())
    tail = len(chunk.rstrip())
    if tail <= lead:
        return None
    return Segment(a + lead, a + tail, chunk[lead:tail])
