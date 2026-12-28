"""Check foundation model output before anyone sees it."""
import json
import re

from privacy import contains_pii

FIELDS = {"summary", "suggested_reply", "sentiment"}
SENTIMENTS = {"positive", "neutral", "negative"}
LINK = re.compile(r"https?://|www\.", re.I)
# The model may not promise money or claim that an action was taken.
PROMISE = re.compile(
    r"\b(?:refund|replacement|compensation|credit(?! card))\b[^.!?]{0,60}\b(?:has been|have been|was|is) (?:issued|processed|approved|sent|granted)\b"
    r"|\b(?:we|i)(?:'ve| have|'ll| will) (?:\w+ )?(?:refund(?:ed)?|compensated?|credit(?:ed)?)\b"
    r"|\bguarantee", re.I)


class InvalidOutput(ValueError):
    """The output has the wrong structure."""


class UnsafeOutput(ValueError):
    """The output has the right structure but must not be shown."""


def validate(raw):
    text = raw.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.S)
    try:
        data = json.loads(fenced.group(1) if fenced else text)
    except json.JSONDecodeError:
        raise InvalidOutput("output is not valid JSON") from None
    if not isinstance(data, dict) or set(data) != FIELDS:
        raise InvalidOutput("output does not have exactly the expected fields")
    if not all(isinstance(value, str) for value in data.values()):
        raise InvalidOutput("every field must be text")
    if data["sentiment"] not in SENTIMENTS:
        raise InvalidOutput("unknown sentiment")
    if not 10 <= len(data["summary"]) <= 400 or not 20 <= len(data["suggested_reply"]) <= 1000:
        raise InvalidOutput("a field is too short or too long")

    shown = data["summary"] + "\n" + data["suggested_reply"]
    if contains_pii(shown):
        raise UnsafeOutput("output contains personal data")
    if LINK.search(shown):
        raise UnsafeOutput("output contains a link")
    if PROMISE.search(data["suggested_reply"]):
        raise UnsafeOutput("output promises money or claims an action was taken")
    return data
