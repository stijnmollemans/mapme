"""Produce real Qwen3-0.6B graphs for the fixtures (spec-fase2 §8, criterion 1).

Runs only in the Internals workflow; the graphs are printed to the job log and uploaded
as an artifact, then committed under tests/fixtures/internals/real/.
"""

import json
import os
from pathlib import Path

import pytest

from mapme.internals import attribute as attribution

PROMPTS = {
    "qwen3_0.6b_nl_btw.json": "Het btw-tarief op frisdrank in België is",
    "qwen3_0.6b_nl_hoofdstad.json": "De hoofdstad van België is",
}


@pytest.mark.skipif(
    os.environ.get("MAPME_INTERNALS_E2E") != "1",
    reason="downloads Qwen3-0.6B and its transcoders; run in the internals CI workflow",
)
@pytest.mark.parametrize("name", sorted(PROMPTS))
def test_real_graph(name):
    item = attribution.compute(
        attribution.RunOptions("qwen3-0.6b", PROMPTS[name], max_feature_nodes=256)
    )
    out = Path(os.environ.get("MAPME_INTERNALS_OUT", "internals-out"))
    out.mkdir(exist_ok=True)
    (out / name).write_text(json.dumps(item.graph.to_dict(), ensure_ascii=False))
    assert item.graph.links
