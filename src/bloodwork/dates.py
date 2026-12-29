"""Recognises dates in text and says in how many ways they were written."""

from __future__ import annotations

import calendar
import re
from datetime import date

import numpy as np

TIME = r"(?:[T ,]+(\d{1,2})[:.](\d{2})(?:[:.](\d{2}))?.*)?$"
STYLES = {
    "2024-12-31": re.compile(r"^\s*(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})" + TIME),
    "20241231T235959": re.compile(r"^\s*((?:1[5-9]|20)\d{2})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})?(?:[.,]\d+)?Z?\s*$"),
    "31/12/2024": re.compile(r"^\s*(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})" + TIME),
    "31.12.2024": re.compile(r"^\s*(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})" + TIME),
    "31-12-2024": re.compile(r"^\s*(\d{1,2})-(\d{1,2})-(\d{4}|\d{2})" + TIME),
    "31 Dec 2024": re.compile(r"^\s*(\d{1,2})[ -]([^\W\d_]{3,9})\.?[ ,-]+(\d{4}|\d{2})" + TIME),
    "Dec 31, 2024": re.compile(r"^\s*([^\W\d_]{3,9})\.? (\d{1,2}),? (\d{4})" + TIME),
    "2024-12": re.compile(r"^\s*((?:1[5-9]|20)\d{2})[-/.](\d{1,2})\s*$"),
    "12/2024": re.compile(r"^\s*(\d{1,2})[-/.]((?:1[5-9]|20)\d{2})\s*$"),
    "Dec 2024": re.compile(r"^\s*([^\W\d_]{3,9})\.?[ -]((?:1[5-9]|20)\d{2})\s*$"),
    "Dec-24": re.compile(r"^\s*([^\W\d_]{3})-(\d{2})\s*$"),  # as Excel writes it
}
ZONE = re.compile(r"\d(Z| ?[+-]\d{2}:?\d{2}| ?(UTC|GMT))\s*$")
MONTHS = {
    m: i
    for i, names in enumerate(
        (
            "jan january oca ocak",
            "feb february şub şubat",
            "mar march mart",
            "apr april nis nisan",
            "may mayıs",
            "jun june haz haziran",
            "jul july tem temmuz",
            "aug august ağu ağustos",
            "sep sept september eyl eylül",
            "oct october eki ekim",
            "nov november kas kasım",
            "dec december ara aralık",
        ),
        1,
    )
    for m in names.split()
}
# Days that programs write down when there is no date
PLACEHOLDERS = {
    (1, 1, 1),
    (1111, 11, 11),
    (1753, 1, 1),
    (1899, 12, 30),
    (1899, 12, 31),
    (1900, 1, 1),
    (1901, 1, 1),
    (1970, 1, 1),
    (2099, 12, 31),
    (2999, 12, 31),
    (9999, 12, 31),
}


class Dates:
    """when: one rising number per text, NaN where there is no date. styles: {style: how many cells}."""

    def __init__(self, texts, counts):
        found = np.full(len(texts), None, dtype=object)
        self.styles, votes = {}, {}
        names = list(STYLES)
        for i, t in enumerate(texts):
            for style in names:
                m = STYLES[style].match(t)
                if m:
                    found[i] = (style, m.groups())
                    self.styles[style] = self.styles.get(style, 0) + int(counts[i])
                    if style != names[0]:  # most columns keep to one style: try the last one first
                        names.remove(style)
                        names.insert(0, style)
                    break
        # 03/04/2024 is March or April. A number above 12 settles it for the whole style
        self.both_orders = []
        day_first = {}
        for style in ("31/12/2024", "31.12.2024", "31-12-2024"):
            pairs = [(int(f[1][0]), int(f[1][1])) for f in found if f is not None and f[0] == style]
            first, second = any(a > 12 for a, _ in pairs), any(b > 12 for _, b in pairs)
            if first and second:
                self.both_orders.append(style)
            votes[style] = (first, second)
            day_first[style] = first or not second and style != "31/12/2024"
        self.day_first = any(day_first[s] and s in self.styles for s in day_first)
        self.when = np.full(len(texts), np.nan)
        self.impossible, self.placeholder = [], np.zeros(len(texts), bool)
        self.century = []  # 2/23/37 is 1937, as 2037 has not come yet. Pandas takes everything up to 68 for this century
        this = date.today().year % 100
        for i, f in enumerate(found):
            if f is None:
                continue
            style, (a, b, *rest) = f
            c, *time = rest or [None]
            if style == "2024-12":  # a month alone counts as its first day
                y, m, d, c = int(a), int(b), 1, a
            elif style in ("12/2024", "Dec 2024", "Dec-24"):
                y, m, d, c = int(b), int(a) if a.isdigit() else MONTHS.get(a.casefold(), 0), 1, b
            elif style in ("2024-12-31", "20241231T235959"):
                y, m, d = int(a), int(b), int(c)
            elif style == "31 Dec 2024":
                y, m, d = int(c), MONTHS.get(b.casefold(), 0), int(a)
            elif style == "Dec 31, 2024":
                y, m, d = int(c), MONTHS.get(a.casefold(), 0), int(b)
            else:
                y, m, d = int(c), int(b), int(a)
                if not day_first[style] or style in self.both_orders and m > 12:
                    m, d = d, m
            short = y <= 99 and len(str(c)) < 4 and style != "2024-12-31"
            old = short and this + 1 < y <= 68
            y += 0 if not short else 2000 if y <= this + 1 else 1900
            if not (1 <= m <= 12 and 1 <= d <= (calendar.monthrange(y, m)[1] if 1 <= y <= 9999 else 31)):
                self.impossible.append(i)
                continue
            clock = sum(int(x or 0) / k for x, k in zip(time, (24, 1440, 86400)))
            self.when[i] = y * 372 + m * 31 + d + min(clock, 0.99999)
            self.placeholder[i] = (y, m, d) in PLACEHOLDERS
            if old:
                self.century.append(i)
        self.zoned = any(len(t) > 16 and ZONE.search(t) for t in texts)
        for i in self.impossible:  # a version such as 1.0.19 is no second way of writing dates
            self.styles[found[i][0]] -= int(counts[i])
        self.styles = {style: k for style, k in self.styles.items() if k}
        self.monthly = set(self.styles) <= {"2024-12", "12/2024", "Dec 2024", "Dec-24"}
        self.rises = bool((np.diff(self.when[np.argsort(np.asarray(texts, str))]) >= 0).all())  # does sorting the texts sort the dates?

    def parts(self):
        """The hour, the day of the week and the month of each text, as small whole numbers from 1. 0 is blank. Only what differs."""
        ok = np.isfinite(self.when)
        when = np.where(ok, self.when, 2000 * 372 + 32)
        day = np.floor(when).astype(int) - 32
        year, month, day_of = day // 372, day % 372 // 31, day % 31
        days = ((year - 1970).astype("M8[Y]").astype("M8[M]") + month).astype("M8[D]") + day_of
        hour = np.floor((when - np.floor(when)) * 24 + 1e-6).astype(int)
        out = []
        for part, enough in (
            (hour + 1, len(np.unique(hour[ok])) > 2),
            (days.astype(int) % 7 + 1, len(np.unique(days[ok])) > 14),
            (month + 1, True),
        ):
            if enough and len(np.unique(part[ok])) > 2:
                out.append(np.where(ok, part, 0))
        return out

    @property
    def told(self):
        """What pd.to_datetime has to be told to read them."""
        if "Dec-24" in self.styles:
            return "format='%b-%y', errors='coerce'"
        return f"format='mixed', dayfirst={self.day_first}, errors='coerce'" + ", utc=True" * self.zoned


def looks_like_dates(texts) -> bool:
    some = texts[:: max(1, len(texts) // 200)][:200]
    return len(some) > 0 and sum(any(s.match(t) for s in STYLES.values()) for t in some) >= 0.8 * len(some)
