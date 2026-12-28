"""Markdown and PDF reports (spec F8, N2, N3; plan step 10).

Reports contain metadata, the disclaimer, prompt, answer, every step with its summary,
relations and annotations, and a diagram of the reasoning flow. Raw reasoning is only
added with ``include_raw=True``.

Model output is untrusted: in Markdown it is escaped so it cannot inject links, images
(which would load remote content when rendered) or HTML.

The PDF uses fpdf2 (pure Python, works on Windows/ARM without system libraries) instead of
WeasyPrint, which needs GTK/Pango on Windows. Fonts come from the operating system.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from fpdf import FPDF

from mapme.branch import describe_branch
from mapme.figures import describe_origin, trace_figures
from mapme.links import Reason, reasons
from mapme.signals import describe, find_signals, is_complete, place
from mapme.trace import PROMPT_STEP, Edge, Node, Trace

TYPE_NL = {
    "rephrase": "Herformulering",
    "assumption": "Aanname",
    "derivation": "Afleiding",
    "check": "Controle",
    "correction": "Correctie",
    "tangent": "Zijspoor",
    "conclusion": "Conclusie",
    "message": "Bericht",
    "tool_call": "Toolaanroep",
    "tool_result": "Toolresultaat",
}
ROLE_NL = {"user": "gebruiker", "system": "systeem", "assistant": "model"}
EDGE_NL = {
    "follows_from": "volgt uit",
    "corrects": "corrigeert",
    "rejects": "verwerpt",
    "alternative_to": "alternatief voor",
    "refers_to": "controleert",
    "result_of": "resultaat van",
}
# Diagram connectors run from the earlier to the later step, so they need the passive form.
EDGE_FLOW_NL = {
    "follows_from": "leidt tot",
    "corrects": "gecorrigeerd door",
    "rejects": "verworpen door",
    "alternative_to": "alternatief",
    "refers_to": "gecontroleerd door",
    "result_of": "geeft",
}
BASIS_NL = {
    "figure": "cijfer",
    "name": "naam",
    "reference": "verwijzing",
    "wording": "woordkeuze",
}
FLAG_NL = {
    "text_without_internal": "tekst zonder interne steun",
    "internal_without_text": "intern sterk, niet in de tekst",
}
EFFECT_NL = {"helps": "helpt", "little": "weinig effect", "opposes": "werkt tegen"}
LABEL_NL = {"error": "fout", "crucial": "cruciaal", "doubtful": "twijfelachtig"}
TYPE_RGB = {
    "rephrase": (219, 234, 254),
    "assumption": (254, 243, 199),
    "derivation": (229, 231, 235),
    "check": (209, 250, 229),
    "correction": (254, 226, 226),
    "tangent": (237, 233, 254),
    "conclusion": (187, 247, 208),
    "message": (224, 231, 255),
    "tool_call": (207, 250, 254),
    "tool_result": (255, 237, 213),
}

VERDICT_NL = {"approved": "Goedgekeurd", "rejected": "Afgekeurd"}
REVIEW_NOTE = (
    "Oordeel van een persoon, ingevuld in MapMe. De naam is niet gecontroleerd en dit is geen "
    "elektronische handtekening."
)

_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()#+\-.!|<>~])")


def md_escape(text: str) -> str:
    """Escape Markdown/HTML so model output renders as plain text."""
    return _MD_SPECIAL.sub(r"\\\1", " ".join(text.split()))


def _mermaid_label(text: str, limit: int = 60) -> str:
    text = " ".join(text.split())
    text = text if len(text) <= limit else text[: limit - 1] + "…"
    return re.sub(r'["<>`{}\[\]|#;]', " ", text)


def _review_rows(trace: Trace) -> list[tuple[str, str]]:
    """The review as (field, value) rows (spec-fase5 K2, K3); empty without one."""
    r = trace.review
    if r is None:
        return []
    rows = [
        ("Oordeel", VERDICT_NL[r.verdict]),
        ("Beoordelaar", r.reviewer),
        ("Datum", r.date.astimezone().strftime("%d-%m-%Y %H:%M (UTC%z)")),
    ]
    if r.remark:
        rows.append(("Opmerking", r.remark))
    if r.outdated:
        rows.append(("Let op", "stappen zijn gewijzigd na deze beoordeling"))
    return rows


def _review_markdown(trace: Trace) -> list[str]:
    rows = _review_rows(trace)
    if not rows:
        return []
    table = [f"| {md_escape(key)} | {md_escape(value)} |" for key, value in rows]
    head = ["## Beoordeling", "", "| Veld | Waarde |", "|---|---|"]
    return [*head, *table, "", f"_{md_escape(REVIEW_NOTE)}_", ""]


def _labels(node) -> str:
    labels = sorted({LABEL_NL[a.label] for a in node.annotations if a.label})
    return f" [{', '.join(labels)}]" if labels else ""


def _agent_line(node: Node) -> str:
    """Turn, writer and tool of a step in an agent run; empty for other traces."""
    if node.turn is None:
        return ""
    parts = [f"Beurt: {node.turn}"]
    if node.role:
        parts.append(f"van: {ROLE_NL[node.role]}")
    if node.tool:
        parts.append(f"tool: {node.tool.name}" + (" (fout)" if node.tool.error else ""))
    return ", ".join(parts)


def to_markdown(trace: Trace, *, include_raw: bool = False) -> str:
    m = trace.meta
    index = {n.id: i + 1 for i, n in enumerate(trace.nodes)}
    out = [
        "# MapMe-rapport",
        "",
        f"> {md_escape(m.disclaimer)}",
        "",
        "| Veld | Waarde |",
        "|---|---|",
        f"| Model | {md_escape(m.model)} |",
        f"| Bron | {md_escape(m.adapter)}{' (externe server)' if m.remote else ''} |",
        f"| Parameters | {md_escape(str(m.params))} |",
        *([f"| Variant | {md_escape(variant)} |"] if (variant := describe_branch(trace)) else []),
        f"| Aangemaakt | {m.created.isoformat()} |",
        f"| Stappen | {len(trace.nodes)} |",
        f"| Ruwe tekst opgenomen | {'ja' if include_raw else 'nee'} |",
        "",
        *_review_markdown(trace),
        "## Vraag",
        "",
        md_escape(trace.prompt) or "_(geen)_",
        "",
        "## Antwoord",
        "",
        md_escape(trace.answer) or "_(geen)_",
        "",
        "## Signalen",
        "",
        *([f"- {md_escape(line)}" for line in _signal_lines(trace)] or ["_(geen)_"]),
        "",
        f"_{md_escape(_signals_note(trace))}_",
        "",
        *_figures_markdown(trace),
        "## Stroom van de redenering",
        "",
        "```mermaid",
        "flowchart TD",
    ]
    for n in trace.nodes:
        label = _mermaid_label(f"{index[n.id]}. {TYPE_NL[n.type.value]}: {n.summary}")
        out.append(f'  n{index[n.id]}["{label}"]')  # an imported id can be any text
    why = reasons(trace)
    for e in trace.edges:  # reading order: earlier step -> later step
        arrow = f"-->|{EDGE_FLOW_NL[e.type.value]}|" if not _only_order(e, why) else "-.->"
        out.append(f"  n{index[e.target]} {arrow} n{index[e.source]}")
    out += ["```", "", "## Stappen", ""]
    for n in trace.nodes:
        out.append(f"### {index[n.id]}. {TYPE_NL[n.type.value]}{_labels(n)}")
        out += ["", md_escape(n.summary), ""]
        source = "lokaal model" if n.summary_source == "model" else "heuristiek"
        if agent := _agent_line(n):
            out.append(f"- {md_escape(agent)}")
        out.append(f"- Samenvatting door: {source}")
        rel = [_relation(e, index, why) for e in trace.edges if e.source == n.id]
        if rel:
            out.append(f"- Relaties: {md_escape('; '.join(rel))}")
        for a in n.annotations:
            tag = f"**{LABEL_NL[a.label]}** " if a.label else ""
            out.append(f"- Annotatie: {tag}{md_escape(a.text)}")
        if include_raw:
            raw = trace.raw_text(n.id).replace("```", "'''")
            out += ["", "Ruwe tekst:", "", "```text", raw, "```"]
        out.append("")
    out += _internals_markdown(trace, include_raw=include_raw)
    return "\n".join(out).rstrip() + "\n"


_Reasons = dict[tuple[str, str], Reason]


def _only_order(e: Edge, why: _Reasons) -> bool:
    reason = why.get((e.source, e.target))
    return reason is not None and reason.basis == "order"


def _relation(e: Edge, index: dict[str, int], why: _Reasons) -> str:
    """ "volgt uit stap 4 (cijfer 7.95)" (spec-verbanden V4, V5)."""
    step = f"stap {index[e.target]}"
    if _only_order(e, why):
        return f"komt na {step} (geen verband gevonden)"
    reason = why.get((e.source, e.target))
    if reason is None:
        return f"{EDGE_NL[e.type.value]} {step}"
    because = f"{BASIS_NL[reason.basis]} {', '.join(reason.on)}".strip()
    return f"{EDGE_NL[e.type.value]} {step} ({because})"


def _signal_lines(trace: Trace) -> list[str]:
    """Signals as "Stap 3: …" or "Antwoord: …" lines (spec-fase3 H4, H9)."""
    index = {n.id: i for i, n in enumerate(trace.nodes, start=1)}
    return [f"{place(s, index).capitalize()}: {describe(s, index)}" for s in find_signals(trace)]


def _figure_rows(trace: Trace) -> tuple[list[tuple[str, str]], str]:
    """Figures of the answer with their origin, and a remark on unused ones (spec-fase4 J1, J3)."""
    figures = trace_figures(trace)
    if figures is None:
        return [], ""
    index = {n.id: i for i, n in enumerate(trace.nodes, start=1)}
    unused = ", ".join(figures.unused)
    remark = f"Cijfers uit de vraag die niet terugkomen: {unused}." if unused else ""
    return [(f.value, describe_origin(f, index)) for f in figures.answer], remark


def _figures_markdown(trace: Trace) -> list[str]:
    rows, remark = _figure_rows(trace)
    if not rows and not remark:
        return []
    out = ["## Herkomst van de cijfers", ""]
    if rows:
        out += ["| Cijfer in het antwoord | Herkomst |", "|---|---|"]
        out += [f"| {md_escape(value)} | {md_escape(origin)} |" for value, origin in rows]
        out.append("")
    if remark:
        out += [md_escape(remark), ""]
    return out


def _signals_note(trace: Trace) -> str:
    note = "Automatische controle met vaste regels. Geen signaal betekent niet dat alles klopt."
    if not is_complete(trace):
        note += " Alleen de samenvattingen zijn gecontroleerd, want de ruwe tekst ontbreekt."
    if trace.check is not None:
        found = "" if trace.check.step else " en vond geen foute stap"
        note += f" Op verzoek las {trace.check.model} mee{found}. Dat model kan zich vergissen."
    return note


def _influence_remark(row: dict[str, Any], trace: Trace, step: str) -> str:
    parts = [FLAG_NL[row["flag"]]] if row["flag"] else []
    if row["effect"]:
        assert trace.internals is not None
        with_step = trace.internals.step_effects[step].probability
        parts.append(f"{EFFECT_NL[row['effect']]} ({with_step:.0%} → {row['without']:.0%})")
    return "; ".join(parts)


def _influence_notes(trace: Trace) -> list[str]:
    """How to read the effects, and which steps still have the old weighting (fase 6 L5)."""
    if trace.internals is None or not trace.internals.step_influence:
        return []
    effects = trace.internals.step_effects
    notes = []
    if effects:
        notes.append(
            "Tussen haakjes: de kans op het antwoordwoord met en zonder die stap. Een stap "
            "weglaten verandert de tekst; het toont niet hoe het model intern redeneert."
        )
    for i, n in enumerate(trace.nodes, start=1):
        if n.id in trace.internals.step_influence and n.id not in effects:
            notes.append(
                f"Stap {i} is berekend met de oude weging, die alle interne verbindingen telt. "
                "Bereken de invloed opnieuw voor de nieuwe weging."
            )
    return notes


def _influence_rows(trace: Trace) -> list[tuple[str, str, str, str]]:
    """Step influence as (step, supported by, share, remark) rows (spec-fase2 G6, G8)."""
    if trace.internals is None:
        return []
    from mapme.internals.step_influence import compare

    index = {n.id: str(i) for i, n in enumerate(trace.nodes, start=1)}
    return [
        (
            index[step],
            "vraag" if row["step"] == PROMPT_STEP else f"stap {index[row['step']]}",
            f"{row['share']:.0%}",
            _influence_remark(row, trace, step),
        )
        for step, shares in trace.internals.step_influence.items()
        for row in compare(trace, step, shares)
        if row["share"] or row["flag"] or row["effect"]
    ]


def _has_internals(trace: Trace) -> bool:
    i = trace.internals
    return i is not None and bool(i.graphs or i.step_influence)


def _internals_markdown(trace: Trace, *, include_raw: bool) -> list[str]:
    """Section "Interne analyse" (spec-fase2 G8, M5); empty for v1 traces."""
    if not _has_internals(trace):
        return []
    from mapme.internals.export import report_lines, top_features
    from mapme.trace import INTERNALS_DISCLAIMER

    out = ["## Interne analyse", "", f"> {md_escape(INTERNALS_DISCLAIMER)}", ""]
    for i, item in enumerate(trace.internals.graphs, start=1):
        out += [f"### Graaf {i}", "", "| Veld | Waarde |", "|---|---|"]
        out += [f"| {k} | {md_escape(v)} |" for k, v in report_lines(item, include_raw=include_raw)]
        out += ["", "| Feature | Laag | Positie | Sterkte |", "|---|---|---|---|"]
        for f in top_features(item):
            label = md_escape(str(f["label"]))
            layer = md_escape(str(f["layer"]))
            out.append(f"| {label} | {layer} | {f['position']} | {f['strength']} |")
        out.append("")
    if rows := _influence_rows(trace):
        out += ["### Interne invloed per stap", ""]
        out += ["| Stap | Steunt intern op | Aandeel | Opmerking |", "|---|---|---|---|"]
        out += [f"| {' | '.join(row)} |" for row in rows] + [""]
        for note in _influence_notes(trace):
            out += [note, ""]
    return out


# --- PDF ---------------------------------------------------------------------------------

FONT_CANDIDATES = [
    # Windows
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
    # macOS
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    # Linux
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
]
CJK_CANDIDATES = [
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simsun.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
]


def _first(paths: list[str]) -> str | None:
    return next((p for p in paths if Path(p).is_file()), None)


class _Report(FPDF):
    def __init__(self) -> None:
        super().__init__(format="A4")
        self.set_auto_page_break(True, margin=15)
        self.set_margins(15, 15, 15)
        font = _first(FONT_CANDIDATES)
        if font:
            self.add_font("body", "", font)
            self._family = "body"
            cjk = _first(CJK_CANDIDATES)
            if cjk:
                self.add_font("cjk", "", cjk)
                self.set_fallback_fonts(["cjk"])
            self._unicode = True
        else:  # no TrueType font found: core font, Latin-1 only
            self._family = "helvetica"
            self._unicode = False

    def multi_cell(self, *args, **kwargs):  # type: ignore[override]
        kwargs.setdefault("new_x", "LMARGIN")  # always continue on a fresh line
        kwargs.setdefault("new_y", "NEXT")
        return super().multi_cell(*args, **kwargs)

    def text_(self, s: str) -> str:
        return s if self._unicode else s.encode("latin-1", "replace").decode("latin-1")

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font(self._family, size=8)
        self.cell(0, 5, self.text_(f"MapMe · pagina {self.page_no()}"), align="C")

    def heading(self, text: str, size: int = 14) -> None:
        self.ln(2)
        self.set_font(self._family, size=size)
        self.multi_cell(0, size * 0.5, self.text_(text))
        self.ln(1)

    def para(self, text: str, size: int = 10) -> None:
        self.set_font(self._family, size=size)
        self.multi_cell(0, 5, self.text_(text or "(geen)"))
        self.ln(1)


def to_pdf(trace: Trace, *, include_raw: bool = False) -> bytes:
    m = trace.meta
    index = {n.id: i + 1 for i, n in enumerate(trace.nodes)}
    pdf = _Report()
    pdf.add_page()
    pdf.heading("MapMe-rapport", 18)
    pdf.set_fill_color(239, 246, 255)
    pdf.set_font(pdf._family, size=9)
    pdf.multi_cell(0, 5, pdf.text_(m.disclaimer), border=1, fill=True)
    pdf.ln(2)
    rows = [
        ("Model", m.model),
        ("Bron", m.adapter + (" (externe server)" if m.remote else "")),
        ("Parameters", str(m.params)),
        *([("Variant", variant)] if (variant := describe_branch(trace)) else []),
        ("Aangemaakt", m.created.isoformat()),
        ("Stappen", str(len(trace.nodes))),
        ("Ruwe tekst opgenomen", "ja" if include_raw else "nee"),
    ]
    for key, value in rows:
        pdf.set_font(pdf._family, size=9)
        pdf.cell(45, 5, pdf.text_(key))
        pdf.multi_cell(0, 5, pdf.text_(value))
    if review := _review_rows(trace):
        pdf.heading("Beoordeling")
        pdf.para("\n".join(f"{key}: {value}" for key, value in review), 10)
        pdf.para(REVIEW_NOTE, 8)
    pdf.heading("Vraag")
    pdf.para(trace.prompt)
    pdf.heading("Antwoord")
    pdf.para(trace.answer)

    pdf.heading("Signalen")
    pdf.para("\n".join(_signal_lines(trace)))
    pdf.para(_signals_note(trace), 8)
    rows, remark = _figure_rows(trace)
    if rows or remark:
        pdf.heading("Herkomst van de cijfers")
        pdf.para("\n".join([*(f"{value}: {origin}" for value, origin in rows), remark]).strip(), 9)
    pdf.heading("Stroom van de redenering")
    _flow(pdf, trace, index)

    why = reasons(trace)
    pdf.heading("Stappen")
    for n in trace.nodes:
        pdf.heading(f"{index[n.id]}. {TYPE_NL[n.type.value]}{_labels(n)}", 11)
        pdf.para(n.summary)
        rel = [_relation(e, index, why) for e in trace.edges if e.source == n.id]
        details = [
            "Samenvatting door: "
            + ("lokaal model" if n.summary_source == "model" else "heuristiek")
        ]
        if agent := _agent_line(n):
            details.insert(0, agent)
        if rel:
            details.append("Relaties: " + "; ".join(rel))
        details += [
            "Annotatie: " + (f"[{LABEL_NL[a.label]}] " if a.label else "") + a.text
            for a in n.annotations
        ]
        pdf.para("\n".join(details), 9)
        if include_raw:
            pdf.set_fill_color(243, 244, 246)
            pdf.set_font(pdf._family, size=8)
            pdf.multi_cell(0, 4, pdf.text_(trace.raw_text(n.id)), fill=True)
            pdf.ln(2)
    _internals_pdf(pdf, trace, include_raw=include_raw)
    return bytes(pdf.output())


def _internals_pdf(pdf: _Report, trace: Trace, *, include_raw: bool) -> None:
    if not _has_internals(trace):
        return
    from mapme.internals.export import report_lines, top_features
    from mapme.trace import INTERNALS_DISCLAIMER

    pdf.heading("Interne analyse")
    pdf.set_fill_color(239, 246, 255)
    pdf.set_font(pdf._family, size=9)
    pdf.multi_cell(0, 5, pdf.text_(INTERNALS_DISCLAIMER), border=1, fill=True)
    for i, item in enumerate(trace.internals.graphs, start=1):
        pdf.heading(f"Graaf {i}", 11)
        lines = [f"{k}: {v}" for k, v in report_lines(item, include_raw=include_raw)]
        lines.append("Sterkste features:")
        lines += [
            f"  {f['label']} (laag {f['layer']}, positie {f['position']}, sterkte {f['strength']})"
            for f in top_features(item)
        ]
        pdf.para("\n".join(lines), 9)
    if rows := _influence_rows(trace):
        pdf.heading("Interne invloed per stap", 11)
        lines = [
            f"Stap {step} steunt op {source}: {share}" + (f" ({remark})" if remark else "")
            for step, source, share, remark in rows
        ]
        pdf.para("\n".join(lines + _influence_notes(trace)), 9)


def _flow(pdf: _Report, trace: Trace, index: dict[str, int]) -> None:
    """Steps as boxes in reading order, joined by connectors labelled with the relation.

    Relations to steps further back are written to the right of the box.
    """
    width, line_h, gap = 120, 5, 8
    x = (pdf.w - width) / 2
    why = reasons(trace)
    incoming: dict[str, list[Edge]] = {}
    for e in trace.edges:
        incoming.setdefault(e.source, []).append(e)
    for i, n in enumerate(trace.nodes):
        if pdf.get_y() + 3 * line_h + gap > pdf.h - 20:
            pdf.add_page()
        edges = incoming.get(n.id, [])
        previous = next((e for e in edges if index[e.target] == i), None)
        if i > 0:
            top = pdf.get_y()
            pdf.set_draw_color(107, 114, 128)
            pdf.line(x + width / 2, top, x + width / 2, top + gap)
            if previous is not None and not _only_order(previous, why):
                pdf.set_font(pdf._family, size=7)
                pdf.set_xy(x + width / 2 + 2, top + 1)
                pdf.cell(50, 4, pdf.text_(EDGE_FLOW_NL[previous.type.value]))
            pdf.set_y(top + gap)
        box_top = pdf.get_y()
        further: dict[str, list[str]] = {}
        for e in edges:
            if e is not previous:
                further.setdefault(EDGE_NL[e.type.value], []).append(str(index[e.target]))
        for row, (name, steps) in enumerate(further.items()):
            pdf.set_font(pdf._family, size=7)
            pdf.set_xy(x + width + 2, box_top + 1 + 4 * row)
            word = "stap" if len(steps) == 1 else "stappen"
            pdf.cell(40, 4, pdf.text_(f"{name} {word} {', '.join(steps)}"))
        is_correction = n.type.value == "correction"
        pdf.set_draw_color(*((220, 38, 38) if is_correction else (107, 114, 128)))
        pdf.set_fill_color(*TYPE_RGB[n.type.value])
        pdf.set_font(pdf._family, size=8)
        label = f"{index[n.id]}. {TYPE_NL[n.type.value]}{_labels(n)}: {n.summary}"
        label = label if len(label) <= 110 else label[:109] + "…"
        pdf.set_xy(x, box_top)
        pdf.multi_cell(width, line_h, pdf.text_(label), border=1, fill=True, align="C")
    pdf.set_draw_color(0, 0, 0)
    pdf.ln(4)
