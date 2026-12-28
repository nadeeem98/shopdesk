import json

import pytest
from botocore.exceptions import ClientError, EndpointConnectionError

import clients
import triage as app
from privacy import mask
from validation import InvalidOutput, UnsafeOutput, validate

GOOD = {"summary": "The customer was charged twice.", "suggested_reply": "Dear [NAME], we are checking this for you.",
        "sentiment": "negative"}
TICKET = {"id": "X", "customer_name": "Nimal Perera",
          "message": "I am Nimal. Charged twice for OR-48213. Card 4111 1111 1111 1111, nimal@example.com, 077 123 4567, "
                     "+94 77 123 4567, NIC 912345678V, 12 Lake Road"}


@pytest.fixture
def cloud(monkeypatch):
    """Replace both cloud calls and record what was sent."""
    sent = []
    monkeypatch.setattr(clients, "classify", lambda text, endpoint=None: sent.append(text) or {"category": "billing", "confidence": 0.9})
    monkeypatch.setattr(clients, "draft", lambda text, category, url=None: sent.append(text) or json.dumps(GOOD))
    return sent


def test_mask_removes_pii_but_keeps_order_number():
    text, counts = mask(TICKET["message"], TICKET["customer_name"])
    for secret in ("Nimal", "4111", "nimal@", "077", "+94", "912345678V", "Lake Road"):
        assert secret not in text
    assert "OR-48213" in text
    assert counts == {"EMAIL": 1, "CARD": 1, "ID": 1, "PHONE": 2, "ADDRESS": 1, "NAME": 1}


def test_no_pii_reaches_either_model(cloud):
    result = app.triage(TICKET)
    assert len(cloud) == 2 and not any("4111" in t or "Nimal" in t or "@" in t for t in cloud)
    assert result["draft_source"] == "foundation model" and result["needs_review"] is False


@pytest.mark.parametrize("raw", ["hello", "[]", json.dumps({"summary": "x"}), json.dumps({**GOOD, "extra": "x"}),
                                 json.dumps({**GOOD, "sentiment": "angry"}), json.dumps({**GOOD, "summary": 5})])
def test_wrong_structure_is_rejected(raw):
    with pytest.raises(InvalidOutput):
        validate(raw)


@pytest.mark.parametrize("reply", [
    "Your refund has been approved, thank you.", "We will refund you today, sorry about this.",
    "Please visit http://bad.example.com for help.", "Please email help@example.com to continue."])
def test_unsafe_reply_is_rejected(reply):
    with pytest.raises(UnsafeOutput):
        validate(json.dumps({**GOOD, "suggested_reply": reply}))


def test_fenced_json_and_careful_reply_are_accepted():
    reply = "Sorry that your payment was processed twice. An agent will check if a refund is possible."
    assert validate("```json\n" + json.dumps({**GOOD, "suggested_reply": reply}) + "\n```")["suggested_reply"] == reply


@pytest.mark.parametrize("simulate", ["unsafe-output", "bad-output"])
def test_rejected_draft_becomes_safe_template(cloud, simulate):
    result = app.triage(TICKET, simulate)
    assert result["draft_source"] == "safe template" and result["needs_review"]
    assert "refund.example.com" not in json.dumps(result)


def test_foundation_model_outage(cloud, monkeypatch):
    def down(*_):
        raise EndpointConnectionError(endpoint_url="x")
    monkeypatch.setattr(clients, "draft", down)
    result = app.triage(TICKET)
    assert result["category"] == "billing" and result["draft_source"] == "safe template" and result["needs_review"]


def test_ml_outage(cloud, monkeypatch):
    def down(*_):
        raise ClientError({"Error": {"Code": "ValidationError", "Message": "x"}}, "InvokeEndpoint")
    monkeypatch.setattr(clients, "classify", down)
    result = app.triage(TICKET)
    assert result["category"] == "unassigned" and result["needs_review"]


def test_guardrail_block(cloud, monkeypatch):
    def blocked(*_):
        raise clients.GuardrailBlocked("blocked by the Bedrock guardrail")
    monkeypatch.setattr(clients, "draft", blocked)
    assert app.triage(TICKET)["draft_source"] == "safe template"


def test_low_confidence_needs_review(cloud, monkeypatch):
    monkeypatch.setattr(clients, "classify", lambda *_: {"category": "billing", "confidence": 0.3})
    assert app.triage(TICKET)["needs_review"]
