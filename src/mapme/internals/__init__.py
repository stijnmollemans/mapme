"""Phase 2: model internals via attribution graphs (spec-fase2.md).

This package must stay importable without torch or circuit-tracer (M1): only the
optional ``attribute`` module (later step) needs the ``mapme[internals]`` extra.
"""

from mapme.internals.graph import AttributionGraph, GraphLink, GraphMetadata, GraphNode

__all__ = ["AttributionGraph", "GraphLink", "GraphMetadata", "GraphNode"]
