"""Recognises personal data by its own rules, such as the check digit of a card number, never by the name of the column."""

from __future__ import annotations

import re

import numpy as np

EMAIL = r"[\w.+\-]+@(?!\dx\.)[\w\-]+(?:\.[\w\-]+)*\.[A-Za-z]{2,}"
PHONE = re.compile(r"\+\d{1,3}[ ().\-/]*(\d[ ().\-/]*){7,12}|\(?\d{3}\)?[ .\-]\d{3}[ .\-]\d{4}|0\d{3}[ .\-]\d{3}[ .\-]\d{2}[ .\-]\d{2}")
IP = re.compile(r"(?!0\.)((25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(25[0-5]|2[0-4]\d|1?\d?\d)")
CARD = re.compile(r"(4\d{12}(\d{3})?|5[1-5]\d{14}|2[2-7]\d{14}|3[47]\d{13}|6(011|5\d\d)\d{12})")
SSN = re.compile(r"(?!000|666|9)\d{3}-(?!00)\d{2}-(?!0000)\d{4}")  # United States
NINO = re.compile(r"[A-CEGHJ-PR-TW-Z]{2} ?\d{2} ?\d{2} ?\d{2} ?[A-D]")  # United Kingdom
FISCALE = re.compile(r"[A-Z]{6}\d{2}[A-EHLMPRST]\d{2}[A-Z]\d{3}[A-Z]")  # Italy


def _digits(t):
    return [int(x) for x in t]


def card(t):
    t = re.sub(r"[ \-]", "", t)
    if not CARD.fullmatch(t):
        return False
    d = _digits(t)[::-1]
    return (sum(d[::2]) + sum(sum(divmod(2 * x, 10)) for x in d[1::2])) % 10 == 0


def iban(t):
    t = t.replace(" ", "").upper()
    return bool(re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", t)) and int("".join(str(int(x, 36)) for x in t[4:] + t[:4])) % 97 == 1


def _turkey(d):
    return d[0] > 0 and (7 * sum(d[:9:2]) - sum(d[1:8:2])) % 10 == d[9] and sum(d[:10]) % 10 == d[10]


def _brazil(d):
    return len(set(d)) > 1 and all(sum(x * w for x, w in zip(d, range(k + 1, 1, -1))) * 10 % 11 % 10 == d[k] for k in (9, 10))


def _poland(d):
    month, day = (10 * d[2] + d[3]) % 20, 10 * d[4] + d[5]
    return 1 <= month <= 12 and 1 <= day <= 31 and (10 - sum(x * w for x, w in zip(d, (1, 3, 7, 9) * 3)) % 10) % 10 == d[10]


def national(t):
    """Numbers that a state gives to a person, as far as they carry a check digit or a form of their own."""
    if NINO.fullmatch(t) or FISCALE.fullmatch(t):
        return True
    t = re.sub(r"[ .\-]", "", t).upper()
    if re.fullmatch(r"\d{11}", t):
        d = _digits(t)
        return _turkey(d) or _brazil(d) or _poland(d)
    if re.fullmatch(r"\d{17}[\dX]", t):  # China
        return "10X98765432"[sum(int(x) * w for x, w in zip(t, (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2))) % 11] == t[17]
    if re.fullmatch(r"\d{8}[A-Z]", t):  # Spain
        return "TRWAGMYFPDXBNJZSQVHLCKE"[int(t[:8]) % 23] == t[8]
    return bool(re.fullmatch(r"[12]\d{14}", t)) and 97 - int(t[:13]) % 97 == int(t[13:])  # France


KINDS = {
    "email": re.compile(EMAIL).fullmatch,
    "card": card,
    "iban": iban,
    "national": national,
    "ssn": SSN.fullmatch,
    "phone": PHONE.fullmatch,
    "ip": IP.fullmatch,
}


def kind_of(c):
    """What a column holds when nearly all of its values are of one kind. A chance hit or two does not count."""
    if c.dates or c.distinct < 5 or c.is_number and (not c.is_whole or c.written):
        return None
    real = np.flatnonzero(~c.disguised)
    if len(real) < 5:
        return None
    at = real[np.linspace(0, len(real) - 1, min(len(real), 100)).astype(int)]
    texts = [str(c.texts[i]).strip() if c.texts is not None else str(int(c.values[i])) for i in at]
    if not all(7 <= len(t) <= 64 for t in texts[:5]):
        return None
    return next((kind for kind, test in KINDS.items() if sum(bool(test(t)) for t in texts) >= 0.9 * len(texts)), None)
