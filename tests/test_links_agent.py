"""Links between steps in an agent run (spec-verbanden V1, V5)."""

import json

from mapme.agent import Event, _Builder
from mapme.export import to_csv
from mapme.links import reasons
from mapme.load import load_trace
from mapme.trace import AGENT_TYPES, EdgeType, NodeType

RUN = {
    "messages": [
        {"role": "user", "content": "What do 37 lamps of 14 euro cost, with 21% VAT?"},
        {
            "role": "assistant",
            "reasoning_content": "The lamps cost 37 * 14 = 518 euro.\n\n"
            "Delivery is not mentioned anywhere.\n\nWith VAT that is 518 * 1.21 = 626.78 euro.",
            "content": None,
            "tool_calls": [
                {"id": "c1", "function": {"name": "stock", "arguments": '{"item": "lamp"}'}}
            ],
        },
        {"role": "tool", "tool_call_id": "c1", "content": '{"stock": 518}'},
        {
            "role": "assistant",
            "reasoning_content": "There is stock.\n\nSo the order can go through.",
            "content": "626.78 euro",
        },
    ]
}


def test_reasoning_in_an_agent_run_links_to_the_step_it_uses():
    trace = load_trace(json.dumps(RUN))
    ids = [n.id for n in trace.nodes if n.type not in AGENT_TYPES]
    why = reasons(trace)
    assert why[ids[2], ids[0]].basis == "figure"
    assert why[ids[1], ids[0]].basis == "order"


def test_events_of_the_agent_keep_their_own_relations_without_a_basis():
    trace = load_trace(json.dumps(RUN))
    why = reasons(trace)
    kinds = {n.id: n.type for n in trace.nodes}
    results = [e for e in trace.edges if e.type is EdgeType.RESULT_OF]
    assert len(results) == 1 and kinds[results[0].target] is NodeType.TOOL_CALL
    for source, target in why:
        assert not {kinds[source], kinds[target]} & AGENT_TYPES
    assert "edges.csv" in to_csv(trace)


def test_reasoning_split_over_two_events_is_linked_as_one_run():
    events = [
        Event("reasoning", "The lamps cost 37 * 14 = 518 euro.\n\nDelivery is not mentioned."),
        Event("reasoning", "With VAT that is 518 * 1.21 = 626.78 euro."),
        Event("call", "{}", name="stock"),
    ]
    _, nodes, edges = _Builder("").build(events)
    last = nodes[-2].id
    assert [e.target for e in edges if e.source == last] == [nodes[0].id]
