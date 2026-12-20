from pathlib import Path

import pytest

from mapme.parsers import ParseError, parse_any, parse_harmony, parse_think_tags

FIXTURES = Path(__file__).parent / "fixtures"

# fixture -> (source_format, model, thinking must contain, expected answer)
GOLDEN = {
    "deepseek_r1_tags.txt": ("think_tags", None, "17 + 20 = 37", "The answer is **42**."),
    "qwen3_open_template.txt": (
        "think_tags",
        None,
        "EU seat",
        "The capital of Belgium is Brussels.",
    ),
    "gpt_oss_harmony.txt": ("harmony", "gpt-oss", "12*10=120", "12 × 12 = 144."),
    "ollama_chat.json": ("ollama", "qwen3:8b", "3 * 1000", "3 km is 3000 m."),
    "ollama_stream.ndjson": ("ollama", "deepseek-r1:8b", "First, 5 squared", "25"),
    "openai_vllm.json": ("openai", "amazon/ergo", "2^10", "1024"),
    "openai_stream.sse": ("openai", "gpt-oss-20b", "leap year: 366.", "366 days."),
    "openai_tags_in_content.json": ("openai", "deepseek-r1", "Half of 50", "25"),
}


@pytest.mark.parametrize("name", sorted(GOLDEN))
def test_golden_traces(name):
    fmt, model, thinking_part, answer = GOLDEN[name]
    raw = parse_any((FIXTURES / name).read_text(encoding="utf-8"))
    assert raw.source_format == fmt
    assert raw.model == model
    assert thinking_part in raw.thinking
    assert raw.answer == answer
    assert "<think>" not in raw.thinking and "</think>" not in raw.answer


def test_multiple_think_blocks_are_joined():
    raw = parse_think_tags("<think>a</think>x<think>b</think>y")
    assert raw.thinking == "a\n\nb"
    assert raw.answer == "xy"


def test_unclosed_think_is_treated_as_reasoning():
    raw = parse_think_tags("<think>still reasoning")
    assert raw.thinking == "still reasoning"
    assert raw.answer == ""


def test_plain_text_has_no_reasoning():
    raw = parse_any("Just an answer.")
    assert raw.source_format == "plain"
    assert raw.thinking == ""


def test_harmony_ignores_commentary_channel():
    text = (
        "<|start|>assistant<|channel|>analysis<|message|>think<|end|>"
        '<|start|>assistant<|channel|>commentary to=functions.x<|message|>{"a":1}<|call|>'
        "<|start|>assistant<|channel|>final<|message|>done<|return|>"
    )
    raw = parse_harmony(text)
    assert (raw.thinking, raw.answer) == ("think", "done")


def test_harmony_without_messages_raises():
    with pytest.raises(ParseError):
        parse_harmony("<|channel|>")


def test_unknown_json_raises():
    with pytest.raises(ParseError):
        parse_any('{"foo": 1}')
