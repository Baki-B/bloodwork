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


# The last word of a column that names things instead of measuring them
NAMING = set(
    "id ids key uuid guid code kod kodu no nr num number numara numarası index idx serial rownames rowname zip zipcode postcode plz fips barcode isbn ean upc sku".split()
)
# customerid and patid are names too, but these only look like it
PLAIN = set(
    "paid unpaid prepaid repaid overpaid bid rebid covid grid hybrid valid invalid solid liquid acid fluid rapid humid arid steroid thyroid android asteroid aid medicaid raid "
    "kid lid mid amid did rid said maid void avoid pyramid ellipsoid centroid lipid amyloid opioid squid vivid ovoid typhoid diploid haploid logwid bladewid".split()
)


CALENDAR = set(
    "year yr quarter month week weekday day hour minute jahr monat woche stunde annee année mois semaine jour heure ano año mes semana dia día hora "
    "anno mese giorno yıl yil ay hafta gün gun saat dakika".split()
)


def is_time(name):
    """Year, birth_month and "Day of birth" say when. A price per day does not."""
    w = words(name)
    return bool(w and CALENDAR & {w[0], w[-1]} and "per" not in w)


def is_naming(name):
    """customer_id, "Order No" and zip: the numbers in such a column are names. Nobody averages them."""
    w = words(name)
    while len(w) > 1 and w[-1].isdigit() and w[-2] in ("id", "code", "key", "zip", "unnamed"):  # but NO2 is a gas
        w.pop()
    if not w or str(name).strip() == "NO":
        return False
    last = w[-1]
    return last in NAMING or w[0] in ("id", "unnamed") or "".join(w) == "rownames" or last.endswith("id") and last not in PLAIN
