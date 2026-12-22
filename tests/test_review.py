"""Approve or reject an analysis (spec-fase5 K1-K3)."""

import csv
import io
import json
import zipfile
from datetime import UTC, datetime
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from mapme.load import load_trace
from mapme.report import to_markdown, to_pdf
from mapme.server import create_app

TEXT = "<think>First 17 + 25 = 42.\n\nSo it is 42.</think>42"
REVIEW = {"verdict": "approved", "reviewer": "An  Peeters ", "remark": "Nagerekend."}


@pytest.fixture
def client():
    return TestClient(create_app(), base_url="http://localhost")


@pytest.fixture
def url(client):
    view = client.post("/api/import", json={"text": TEXT, "prompt": "17+25?"}).json()
    assert "review" not in view
    return f"/api/traces/{view['id']}"


def export(client, url, fmt):
    return client.get(f"{url}/export?format={fmt}")


def test_a_review_has_a_name_and_the_time_of_this_computer(client, url):
    review = client.put(f"{url}/review", json=REVIEW).json()["review"]
    assert review["verdict"] == "approved" and review["reviewer"] == "An Peeters"
    age = datetime.now(UTC) - datetime.fromisoformat(review["date"])
    assert 0 <= age.total_seconds() < 60
    assert review["outdated"] is False


def test_every_export_shows_the_review_and_json_keeps_it(client, url):
    client.put(f"{url}/review", json=REVIEW)
    text = export(client, url, "json").text
    assert json.loads(text)["schema"] == "mapme.trace/3"
    again = client.post("/api/import", json={"text": text}).json()
    assert again["review"]["reviewer"] == "An Peeters"
    markdown = export(client, url, "markdown").text
    assert "| Oordeel | Goedgekeurd |" in markdown and "| Beoordelaar | An Peeters |" in markdown
    assert "geen elektronische handtekening" in markdown
    assert to_pdf(load_trace(text)).startswith(b"%PDF")
    with zipfile.ZipFile(io.BytesIO(export(client, url, "csv").content)) as z:
        meta = dict(csv.reader(io.StringIO(z.read("meta.csv").decode("utf-8-sig"))))
    assert meta["review_verdict"] == "approved" and meta["review_outdated"] == "false"
    assert "An Peeters" in "".join(ET.fromstring(export(client, url, "graphml").text).itertext())


@pytest.mark.parametrize(
    "patch", [{"type": "check"}, {"annotations": [{"text": "x", "label": "error"}]}]
)
def test_a_change_after_the_review_stays_visible(client, url, patch):
    client.put(f"{url}/review", json=REVIEW)
    view = client.patch(f"{url}/nodes/n1", json=patch).json()
    assert view["review"]["outdated"] is True and view["review"]["reviewer"] == "An Peeters"
    assert "gewijzigd na deze beoordeling" in export(client, url, "markdown").text
    assert client.put(f"{url}/review", json=REVIEW).json()["review"]["outdated"] is False


def test_saving_the_same_value_does_not_outdate_the_review(client, url):
    view = client.put(f"{url}/review", json=REVIEW).json()
    same = {"type": view["nodes"][0]["type"], "annotations": []}
    assert client.patch(f"{url}/nodes/n1", json=same).json()["review"]["outdated"] is False
    client.post(f"{url}/summaries", json={})  # restores the default summaries: nothing changes
    assert client.get(url).json()["review"]["outdated"] is False


def test_withdrawing_removes_the_name_and_the_newer_schema(client, url):
    client.put(f"{url}/review", json=REVIEW)
    assert "review" not in client.delete(f"{url}/review", headers=JSON).json()
    text = export(client, url, "json").text
    assert "Peeters" not in text and json.loads(text)["schema"] == "mapme.trace/1"


JSON = {"Content-Type": "application/json"}


@pytest.mark.parametrize(
    "change", [{"reviewer": "  "}, {"reviewer": "x" * 121}, {"verdict": "maybe"}]
)
def test_an_incomplete_review_is_refused(client, url, change):
    assert client.put(f"{url}/review", json={**REVIEW, **change}).status_code == 422
    assert "review" not in client.get(url).json()


def test_a_name_cannot_smuggle_markup_or_a_formula(client, url):
    bad = {
        **REVIEW,
        "reviewer": "=HYPERLINK(1)",
        "remark": "![x](http://evil.example/a)\n| a | b |",
    }
    client.put(f"{url}/review", json=bad)
    trace = load_trace(export(client, url, "json").text)
    markdown = to_markdown(trace)
    assert "![x](" not in markdown and "| a | b |" not in markdown
    with zipfile.ZipFile(io.BytesIO(export(client, url, "csv").content)) as z:
        meta = dict(csv.reader(io.StringIO(z.read("meta.csv").decode("utf-8-sig"))))
    assert not meta["reviewer"].startswith("=")
