"""Real models open steps with filler; the summary must say what the step is about."""

import pytest

from mapme.summarise import HeuristicSummariser


@pytest.mark.parametrize(
    ("step", "summary"),
    [
        ("Okay, let's see. The customer bought 3 loaves.", "The customer bought 3 loaves."),
        ("Hmm, let me think. The VAT is 6%. Fine.", "The VAT is 6%."),
        ("Oké, even denken. De btw is 21%.", "De btw is 21%."),
        ("Let's see.", "Let's see."),
        ("Let's see what the VAT is. It is 6%.", "Let's see what the VAT is."),
    ],
)
def test_filler_sentence_is_skipped(step, summary):
    assert HeuristicSummariser()(step)[0] == summary
