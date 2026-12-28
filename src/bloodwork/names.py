"""What the name of a column says about it."""

from __future__ import annotations

import re

LOW, HIGH = "[^\\W\\d_A-ZÇĞİÖŞÜ]", "[A-ZÇĞİÖŞÜ]"
JOINT = re.compile(
    f"(?<={LOW})(?={HIGH})|(?<={HIGH})(?={HIGH}{LOW})|(?<=[^\\W\\d_])(?=\\d)|(?<=\\d)(?=[^\\W\\d_])|(?=[%#$€£])|(?<=[%#$€£])"
)
SPLIT = re.compile(r"[^\w%#$€£]+|_|\s")


def words(name):
    """customerID, customer_id and "Customer ID" are the same two words."""
    return [w.replace("İ", "i").casefold() for w in SPLIT.split(JOINT.sub(" ", str(name))) if w]
