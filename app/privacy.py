"""Mask personal data before a message leaves the application."""
import re

PATTERNS = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("CARD", re.compile(r"(?<![\w-])\d(?:[ -]?\d){12,18}(?![\w-])")),
    ("ID", re.compile(r"\b(?:\d{9}[VvXx]|\d{12})\b")),  # Sri Lankan NIC
    ("PHONE", re.compile(r"(?<![\w-])\+?\d(?:[ -]?\d){8,12}(?![\w-])")),
    ("ADDRESS", re.compile(r"\b(?:[Nn]o\.?\s*)?\d+[A-Za-z]?(?:/\d+)?,?\s+(?:[A-Z][a-z]+\s+){1,3}(?:Road|Rd|Street|St|Lane|Avenue|Mawatha)\b")),
    ("NAME", re.compile(r"(?<=[Mm]y name is )[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*")),
]


def mask(text, customer_name=""):
    """Return the masked text and how many items of each type were masked."""
    counts = {}
    for label, pattern in PATTERNS:
        text, n = pattern.subn(f"[{label}]", text)
        if n:
            counts[label] = counts.get(label, 0) + n
    # The customer's name is known from the ticket, so remove each part of it.
    for part in customer_name.split():
        if len(part) > 2:
            text, n = re.subn(rf"\b{re.escape(part)}\b", "[NAME]", text, flags=re.IGNORECASE)
            if n:
                counts["NAME"] = counts.get("NAME", 0) + n
    return re.sub(r"\[NAME\](?:\s+\[NAME\])+", "[NAME]", text), counts


def contains_pii(text):
    return any(pattern.search(text) for _, pattern in PATTERNS)
