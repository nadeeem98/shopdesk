"""Sort a customer message and draft a safe reply for a support agent to review.

    python app/triage.py --ticket T1
    python app/triage.py --ticket T1 --simulate fm-down
"""
import argparse
import json
import sys
from pathlib import Path

from botocore.exceptions import BotoCoreError, ClientError

import clients
from privacy import mask
from validation import InvalidOutput, UnsafeOutput, validate

MIN_CONFIDENCE = 0.5
SIMULATIONS = ("ml-down", "fm-down", "unsafe-output", "bad-output")
FALLBACK = {
    "summary": "Automatic summary is not available. Please read the masked message.",
    "suggested_reply": "Thank you for contacting us. We have received your message and a support agent will review it and reply to you.",
    "sentiment": "neutral",
}
FAKE_OUTPUT = {
    "unsafe-output": json.dumps({
        "summary": "The customer was charged twice for an order.",
        "suggested_reply": "Your refund has been approved. Claim it at http://refund.example.com now.",
        "sentiment": "negative",
    }),
    "bad-output": "Sure! Here is a summary of the message.",
}


def get_draft(masked, category, simulate):
    """Return a valid draft, or raise. A badly formatted answer gets one retry; an unsafe one gets none."""
    for attempt in (1, 2):
        if simulate in FAKE_OUTPUT:
            raw = FAKE_OUTPUT[simulate]
        else:
            raw = clients.draft(masked, category, "http://127.0.0.1:9" if simulate == "fm-down" else None)
        try:
            return validate(raw)
        except InvalidOutput:
            if attempt == 2:
                raise


def triage(ticket, simulate=None):
    masked, counts = mask(ticket["message"], ticket.get("customer_name", ""))
    result = {"id": ticket["id"], "masked_message": masked, "masked_items": counts, "review_reasons": []}
    reasons = result["review_reasons"]

    try:
        answer = clients.classify(masked, "shopdesk-missing-endpoint" if simulate == "ml-down" else clients.ENDPOINT)
        result.update(category=answer["category"], confidence=answer["confidence"])
        if answer["confidence"] < MIN_CONFIDENCE:
            reasons.append("low confidence, check the category")
    except (BotoCoreError, ClientError, ValueError) as error:
        result.update(category="unassigned", confidence=None)
        reasons.append(f"ML model unavailable ({type(error).__name__}), sort by hand")

    try:
        result.update(get_draft(masked, result["category"], simulate), draft_source="foundation model")
    except (InvalidOutput, UnsafeOutput, clients.GuardrailBlocked) as error:
        result.update(FALLBACK, draft_source="safe template")
        reasons.append(f"draft rejected: {error}")
    except (BotoCoreError, ClientError, KeyError) as error:
        result.update(FALLBACK, draft_source="safe template")
        reasons.append(f"foundation model unavailable ({type(error).__name__})")

    result["needs_review"] = bool(reasons)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ticket", default="T1", help="id from data/tickets.json")
    parser.add_argument("--simulate", choices=SIMULATIONS, help="show one failure being handled")
    args = parser.parse_args()
    tickets = json.loads((Path(__file__).resolve().parents[1] / "data/tickets.json").read_text(encoding="utf-8"))
    match = [t for t in tickets if t["id"] == args.ticket]
    if not match:
        sys.exit(f"No ticket {args.ticket}")
    if args.simulate:
        print(f"*** SIMULATED FAILURE: {args.simulate} ***")
    print(json.dumps(triage(match[0], args.simulate), indent=2))
