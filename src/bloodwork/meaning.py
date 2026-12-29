"""What a column seems to mean, and what follows from that.

There are three sources. The name proposes a meaning and the values decide: a column called "age" is read as an age only when nearly
all of its values are possible ages, so a wrong guess stays silent. The rows say which rules the table keeps (rules.py). And notes
from a person or an assistant go before both: question() asks for them, read_notes() takes the answer."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import numpy as np

from .names import is_naming, words
from .personal import kind_of as personal_kind

# kind: (words that announce it, lowest, highest possible value)
KINDS = {
    "age": ("age ages yaş yas yaşı yasi alter edad idade âge возраст", 0, 123),
    "percent": ("% pct percent percentage perc yüzde yuzde prozent porcentaje pourcentage porcentagem", 0, 100),
    "probability": ("prob probability pvalue pval olasılık olasilik", 0, 1),
    "latitude": ("lat latitude enlem latitud breitengrad", -90, 90),
    "longitude": ("lon lng long longitude boylam longitud längengrad", -180, 180),
    "month": ("month mnth ay monat mes mois mês", 1, 12),
    "hour": ("hour saat stunde hora heure", 0, 24),
    "year": ("year yr yıl yil yılı yili jahr año ano année", 1000, 2100),
    "humidity": ("humidity nem luftfeuchtigkeit humedad", 0, 100),
    "ph": ("ph", 0, 14),
    "size": (
        "height weight length width thickness area distance mass volume duration speed population boy boyu kilo ağırlık agirlik uzunluk genişlik genislik alan mesafe süre sure hız hiz "
        "nüfus nufus gewicht größe länge breite fläche peso altura taille poids",
        0,
        None,
    ),
    "count": (
        "count counts qty quantity kids children rooms bedrooms bathrooms visits siblings births deaths votes goals wins adet sayısı sayisi miktar anzahl cantidad nombre",
        0,
        None,
    ),
    "money": (
        "price prices wage wages salary fare fee rent cost fiyat fiyatı fiyati ücret ucret maaş maas kira tutar preis gehalt miete precio salario prix salaire preço",
        0,
        None,
    ),
}
# With one of these the name means something else: a change of age, a log price, the age of a house
OTHER = set(
    "change changes growth diff difference delta gain loss var variance sd std se error err bias margin dev deviation log ln lag zscore score index idx rank id code group cat "
    "category class bin band sq squared cubed ratio rate adj adjusted residual resid effect coef estimate est trend anomaly net balance profit return returns standardized scaled norm "
    "normalized versus vs over under above below minus relative rel per by since until fark farkı değişim artış oran kod grup sıra".split()
)
AGE_OF = set(
    "house building home property car vehicle company account tree months month days weeks hours bina ev araç şirket ay gün".split()
)
EVENT = set(
    "birth born created ordered order purchase purchased sold sale invoice visit visited admission admitted died death registered signup transaction hired issued "
    "doğum kayıt sipariş satış fatura ziyaret".split()
)
# Whoever is alive has more than 0 of these, and so has every thing that can be measured
NEVER_ZERO = set(
    "height weight length width thickness mass bmi pressure bp glucose cholesterol chol insulin pulse heartbeat hemoglobin haemoglobin population "
    "boy boyu kilo ağırlık agirlik uzunluk genişlik genislik kalınlık tansiyon glikoz şeker kolesterol insülin nabız nabiz nüfus nufus".split()
)
AHEAD = set(
    "due end ends ending expiry expires expiration deadline plan planned scheduled schedule target next maturity valid until to forecast estimated expected renewal "
    "warranty retirement completion finish bitiş son vade planlanan beklenen geçerlilik".split()
)
# A rate can be anything, but the rate of one of these is a percentage: nobody has more graduates than students
SHARE_OF = set(
    "graduation grad retention acceptance admission occupancy attendance participation response conversion literacy employment unemployment dropout completion "
    "turnout success approval vaccination survival".split()
)
FLAGS = 3  # so few different values are a code, not a measurement
SOFT = {"age", "year", "size", "count", "money"}  # these names are used for other things too: a wage may be the logarithm of a wage


def kind_of(c, others=()):
    """(kind, lowest, highest) that the name of the column announces, or None. others: the words in the names of the other columns."""
    w = words(c.name)
    if "rate" in w and SHARE_OF & set(w) and not (OTHER - {"rate"}) & set(w):
        return "percent", 0, 100
    if any(x in OTHER for x in w):
        return None
    hits = {kind: i for kind, (names, _, _) in KINDS.items() for i, x in enumerate(w) if x in names.split()}
    if len(hits) > 1:  # an age in years, visits a month: the time is only the unit
        hits = {kind: i for kind, i in hits.items() if kind not in ("month", "hour", "year")}
    if "percent" in hits and "probability" not in hits:  # a percentage of children is a percentage
        hits = {"percent": hits["percent"]}
    if len(hits) != 1:
        return None
    ((kind, at),) = hits.items()
    low, high = KINDS[kind][1:]
    if kind == "age" and (any(x in AGE_OF for x in w) or at + 1 < len(w) and w[at + 1].isdigit()):  # age5to14 is a group of people
        return None
    if kind in ("latitude", "longitude") and len(w[at]) <= 4:  # "long" means long, unless there is a "lat" beside it
        pair = KINDS["longitude" if kind == "latitude" else "latitude"][0].split()
        return (kind, low, high) if any(x in others for x in pair) else None
    return kind, low, high


def never_zero(name):
    w = words(name)
    never = NEVER_ZERO | set(KINDS["year"][0].split())
    return {"heart", "rate"} <= set(w) or any(x in never for x in w) and not any(x in OTHER for x in w)


def outside(c, low, high):
    """Which of the distinct values lie beyond the limits? A rounding error such as 100.0001 does not count."""
    v = np.where(c.disguised, np.nan, c.values)
    room = 1e-3 * max(abs(low or 0), abs(high or 0))
    with np.errstate(invalid="ignore"):
        return (v < (-np.inf if low is None else low - room)) | (v > (np.inf if high is None else high + room))


def _apart(c, bad, low, high):
    """Is there a gap between what is possible and what is not? A tail that runs over the limit means that the name means something else."""
    v = np.where(c.disguised, np.nan, c.values)
    inside = np.isfinite(v) & ~bad
    for limit, there, wide in ((low, bad & (v < (low or 0)), 0.5), (high, bad & (v > (high or 0)), 0.2)):
        if limit is None or not there.any():
            continue
        far = np.abs(v[inside] - limit)
        usual = np.sort(np.repeat(far, np.minimum(c.counts[inside], 50))[np.repeat(far, np.minimum(c.counts[inside], 50)) > 0])
        if not len(usual) or np.abs(v[there] - limit).min() + usual[0] < wide * usual[len(usual) // 2]:
            return False
    return True


def _fits(c, names):
    """The kind that the name announces, when the values agree with it."""
    known = kind_of(c, names) if c.is_number and not c.is_label and c.distinct > FLAGS and c.filled >= 30 else None
    if not known:
        return None, None
    if known[0] == "year" and ((c.values >= 1000) & (c.values < 1700)).any():  # a table about old times may go back further
        known = "year", None, known[2]
    bad = outside(c, *known[1:])
    k = int(c.counts[bad].sum())
    sure = known[0] not in SOFT or known[0] == "count" and c.is_whole  # -1 and -2 pieces lie right beside 1 and 2, and mean a return
    fine = k <= max(3, 0.02 * c.filled) and k <= 0.05 * c.filled and (not k or sure or _apart(c, bad, *known[1:]))
    return (known, bad) if fine else (None, None)


def _not_yet(c):
    """Days that have not come yet: any in a date of birth, those more than three years ahead in other dates, unless the name speaks
    of a plan. When many lie far ahead, somebody has turned 1946 into 2046."""
    w, t = words(c.name), date.today()
    now, when = t.year * 372 + t.month * 31 + t.day, np.where(c.disguised, np.nan, c.dates.when)
    if any(x in EVENT for x in w):
        tries = [(when > now + 1, 0.02)]
    elif any(x in AHEAD for x in w):
        return None, None
    else:
        tries = [(when > now + 3 * 372, 0.02), (when > now + 15 * 372, 0.5)]
    for bad, most in tries:
        if 0 < c.counts[bad].sum() <= max(3, most * c.filled):
            return ("future", None, None), bad
    return None, None


def impossible_values(s):
    """An age of 5555, a latitude of 99.9, a fare of -10. Only the meaning of the column gives them away."""
    found, names = [], {x for c in s.columns for x in words(c.name)}
    for c in s.columns:
        note = s.notes.get(c.name, {})
        if c.dates:
            kind, bad = _not_yet(c)
        elif c.is_number and ("lowest" in note or "highest" in note):
            kind = "notes", note.get("lowest"), note.get("highest")
            bad = outside(c, *kind[1:])
        else:
            kind, bad = _fits(c, names)
        if kind and bad.any():
            order, k = sorted(np.flatnonzero(bad), key=lambda i: -c.counts[i]), int(c.counts[bad].sum())
            # when much of a column lies beyond the limits, it is the notes that speak of another unit
            found.append([c.name, *kind, k, [c.text(i) for i in order[:3]], c.rows_with(bad), k > 0.05 * c.filled])
    found.sort(key=lambda f: -f[4])
    return sum(f[4] for f in found), {"columns": found}


# ---------- known before the answer, or only afterwards? ----------

LATE = set(
    "after actual assigned awarded cancelled canceled cancellation closed closing completed completion conclusion decision delivered died death deceased "
    "discharge discharged dropoff duration elapsed end ended ending exit expenditure final finish finished followup leaving lost outcome outstanding paid payout penalty "
    "reason recovered recovery recoveries refund refunds refunded rejected resigned resolution resolved result results returned settled settlement stopped survival "
    "terminated termination turns verdict victory winner withdrawn "
    "sonuç sonuc sonucu neden nedeni sebep sebebi iptal iade kapanış bitiş süre süresi taburcu ölüm karar ödenen teslim varış gerçekleşen".split()
)
EARLY = set(
    "previous prior prev past initial planned expected scheduled estimated before history old original baseline marital employment civil family smoking insurance housing "
    "visa military immigration parent mother father week önceki geçmiş medeni planlanan beklenen ilk tahmini sigara".split()
)


def sounds_late(name, target):
    """Does the name speak of something that comes with the answer or after it? It may also hold the name of the answer: price and price_per_m2."""
    w, answer = words(name), words(target)
    if any(x in EARLY for x in w):
        return False
    return any(x in LATE for x in w) or len("".join(answer)) >= 3 and all(x in w for x in answer)


def known_too_late(t):
    """Columns that nobody can know yet at the moment of the prediction. Notes say so for certain. A name only raises the question,
    and it is asked only when the test model leans on the column."""
    notes = t.s.notes
    late = [c.name for c in t.others if notes.get(c.name, {}).get("known") == "after"]
    asked = [
        c.name
        for c in t.others
        if c.name not in t.leaks and not notes.get(c.name, {}).get("known") and t.told[c.name] >= 0.05 and sounds_late(c.name, t.name)
    ]
    asked = sorted(asked, key=lambda c: -t.told[c])[:4]
    if late or not asked:
        return len(late), {"found": late, "asked": [], "with": t.score(seeing=late) if late else 0.0, "without": t.score() if late else 0.0}
    a, b = t.score(), t.score(without=asked)
    if a - b >= 10 and len(asked) > 1:  # which of them is it? The one that helps when the others are gone
        asked = [c for c in asked if t.score(without=[x for x in asked if x != c]) - b >= 5] or asked
    return (
        (len(asked), {"found": [], "asked": asked, "with": a, "without": b})
        if a - b >= 10
        else (0, {"found": [], "asked": [], "with": a, "without": b})
    )


# ---------- how a column was read ----------


def read_as(s):
    """[{column, read, lowest, highest, holds, known, means}]: what was made of every column."""
    out, names = [], {x for c in s.columns for x in words(c.name)}
    for c in s.columns:
        note, real = s.notes.get(c.name, {}), ~c.disguised
        kind, low, high = _fits(c, names)[0] or (None, None, None)
        personal = personal_kind(c)
        many = int(real.sum())
        code = c.is_whole and (
            is_naming(c.name) or c.texts is not None and any(x[:1] == "0" and len(x) > 1 and x.isdigit() for x in c.texts[:200])
        )
        read = (
            "empty"
            if not many
            else personal
            if personal
            else "label"
            if c.is_label
            else "date"
            if c.dates
            else "code"
            if code and many > 2
            else kind
            if kind
            else "one"
            if many == 1
            else "two"
            if many == 2
            else "number"
            if c.is_number
            else "category"
            if many <= 50 or many <= 0.05 * c.filled
            else "text"
        )
        holds = []
        if read in ("two", "category", "one"):
            most = [i for i in np.argsort(-c.counts, kind="stable") if real[i]]
            holds = [str(c.text(i)) for i in most[: 3 if read == "category" else 2]]
        elif c.is_number and not personal and read not in ("label", "code"):
            v = c.numbers()
            v = v[np.isfinite(v)]  # and not "Inf"
            holds = [float(x) for x in np.quantile(v, (0.01, 0.99), method="nearest" if c.is_whole else "linear")] if len(v) else []
        elif c.dates and read == "date":
            holds = [int((x - 32) // 372) for x in np.nanquantile(c.scale(), (0, 1))]
        out.append(
            {
                "column": c.name,
                "read": read,
                "lowest": note.get("lowest", low),
                "highest": note.get("highest", high),
                "different": many,
                "holds": holds,
                "known": note.get("known"),
                "means": note.get("means"),
            }
        )
    return out


# ---------- asking a person or an assistant ----------

ASK = {
    "en": {
        "about": "I am checking a table before I work with it. You see its columns below, but none of its rows.",
        "target": 'A model is supposed to predict the column "{t}".',
        "tell": "Tell me for every column:",
        "known": '- known: "before" if the value is known at the moment of the prediction, "after" if it is written down together with the answer or later, "unsure" if that depends on something you cannot see',
        "limits": "- lowest, highest: the limits of what is possible in the real world, and null where there is none",
        "means": "- means: what the column holds, in a few words",
        "form": "Answer with JSON and nothing else, in this form:",
        "more": "What the table is about: (you can add a sentence here)",
        "columns": "Columns:",
        "whole": "whole numbers, about {a} to {b}",
        "number": "numbers, about {a} to {b}",
        "zeros": ", 0 in {p}% of the rows",
        "blank": ", blank in {p}% of the rows",
        "date": "dates, {a} to {b}",
        "words": "{n} different values, such as {v}",
        "many": "{n} different texts",
        "personal": "personal data",
        "one": "always the same value",
        "alike": "({n} columns, # stands for a number, one answer is enough)",
    },
    "tr": {
        "about": "Üstünde çalışmadan önce bir tabloyu kontrol ediyorum. Aşağıda sütunlarını görüyorsun, satırlarını görmüyorsun.",
        "target": 'Bir model "{t}" sütununu tahmin edecek.',
        "tell": "Her sütun için şunları söyle:",
        "known": '- known: değer tahmin anında biliniyorsa "before", cevapla birlikte ya da daha sonra yazılıyorsa "after", göremediğin bir şeye bağlıysa "unsure"',
        "limits": "- lowest, highest: gerçek hayatta mümkün olan en düşük ve en yüksek değer, sınır yoksa null",
        "means": "- means: sütunda ne olduğu, birkaç kelimeyle",
        "form": "Yalnızca JSON ile, şu biçimde cevap ver:",
        "more": "Tablonun konusu: (istersen buraya bir cümle ekle)",
        "columns": "Sütunlar:",
        "whole": "tam sayılar, yaklaşık {a} ile {b} arası",
        "number": "sayılar, yaklaşık {a} ile {b} arası",
        "zeros": ", satırların %{p} kadarında 0",
        "blank": ", satırların %{p} kadarında boş",
        "date": "tarihler, {a} ile {b} arası",
        "words": "{n} farklı değer, örneğin {v}",
        "many": "{n} farklı metin",
        "personal": "kişisel bilgi",
        "alike": "({n} sütun, # yerinde bir sayı var, tek cevap yeter)",
        "one": "hep aynı değer",
    },
}


def _about(x):
    """Two digits are enough to say what a column holds: 1234.5 is about 1200."""
    x = float(f"{x:.2g}")
    return f"{x:.0f}" if x == int(x) else f"{x:g}"


def _alike(name):
    return re.sub(r"\d+", "#", name)


def question(s, target=None, lang="en"):
    """A question that any assistant can answer, ready to be copied. It holds no row: numbers are rounded, dates are years, and a
    word is only given away when many rows share it."""
    say, lines, alike = ASK[lang], [], {}
    for c, r in zip(s.columns, read_as(s)):
        if c.name == target or r["read"] in ("label", "empty"):
            continue
        alike.setdefault((_alike(c.name), r["read"]), []).append((c, r["holds"]))
    for c, r in zip(s.columns, read_as(s)):
        if c.name == target or r["read"] in ("label", "empty"):
            continue
        named, family = json.dumps(c.name, ensure_ascii=False), alike[_alike(c.name), r["read"]]
        if len(family) >= 10:  # gene1 to gene3000: one line and one answer for all of them
            if c is not family[0][0]:
                continue
            named = json.dumps(_alike(c.name), ensure_ascii=False) + " " + say["alike"].format(n=len(family))
            if c.is_number and all(len(h) == 2 and isinstance(h[0], float) for _, h in family):
                r = r | {"holds": [min(h[0] for _, h in family), max(h[1] for _, h in family)]}
        p = round(100 * (c.missing + c.counts[c.disguised].sum()) / max(c.n, 1))
        blank = say["blank"].format(p=p) if p else ""
        if r["read"] in ("one", "two", "category", "code") and not c.is_number or c.is_number and (c.distinct <= 6 or r["read"] == "code"):
            common = [
                str(c.text(i)) for i in np.argsort(-c.counts, kind="stable") if not c.disguised[i] and c.counts[i] >= max(5, 0.01 * c.n)
            ][:6]
            what = (
                say["words"].format(n=r["different"], v=", ".join(json.dumps(v[:40], ensure_ascii=False) for v in common))
                if common
                else say["many"].format(n=r["different"])
            )
        elif r["read"] == "date":
            what = say["date"].format(a=r["holds"][0], b=r["holds"][1])
        elif c.is_number and r["holds"]:
            zero = round(100 * c.counts[c.values == 0].sum() / max(c.filled, 1))
            what = say["whole" if c.is_whole else "number"].format(a=_about(r["holds"][0]), b=_about(r["holds"][1]))
            what += say["zeros"].format(p=zero) if zero >= 5 and c.counts[c.values < 0].sum() == 0 else ""
        else:
            what = say["many"].format(n=r["different"]) if r["read"] == "text" else say["personal"]
        lines.append(f"- {named}: {what}{blank}")
    form = {"known": "before"} if target else {}
    form = json.dumps(
        {"age": {**form, "lowest": 0, "highest": 120, "means": "age in years" if lang == "en" else "yıl olarak yaş"}}, ensure_ascii=False
    )
    head = [
        say["about"] + (" " + say["target"].format(t=target) if target else ""),
        say["tell"],
        *([say["known"]] if target else []),
        say["limits"],
        say["means"],
        "",
        say["form"],
        form,
        "",
        say["more"],
        "",
        say["columns"],
    ]
    return "\n".join([*head, *lines]) + "\n"


KNOWN = {"before": "before", "after": "after", "önce": "before", "once": "before", "sonra": "after"}


def read_notes(x):
    """Notes about columns: a dict, the answer of an assistant, or a file that holds it. An assistant likes to put words around its JSON."""
    if not isinstance(x, dict):
        text = str(x)
        text = text if "{" in text else Path(text).read_text(encoding="utf-8-sig")
        a, b = text.find("{"), text.rfind("}")
        try:
            x = json.loads(re.sub(r",(\s*[}\]])", r"\1", text[a : b + 1]))  # a comma too many is no reason to stop
        except json.JSONDecodeError as e:
            raise ValueError(f'the notes hold no valid JSON, such as {{"age": {{"lowest": 0}}}}: {e}') from None
    inner = x.get("columns")
    if isinstance(inner, dict) and all(isinstance(v, dict) for v in inner.values()):
        x = inner
    out = {}
    for name, note in x.items():
        if not isinstance(note, dict):
            raise ValueError(f'the notes for {name!r} should look like {{"known": "before", "lowest": 0, "highest": 120}}')
        low, high = _limit(note.get("lowest")), _limit(note.get("highest"))
        if low is not None and high is not None and low > high:
            low, high = high, low
        kept = {
            "known": KNOWN.get(str(note.get("known", "")).strip().casefold()),
            "lowest": low,
            "highest": high,
            "means": " ".join(str(note.get("means") or "").split())[:200] or None,
        }
        out[str(name)] = {k: v for k, v in kept.items() if v is not None}
    return out


def _limit(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if np.isfinite(v) else None


def take_notes(s, notes):
    """Lays the notes beside the columns they speak of. Returns the names that the table does not have."""
    loose, unknown = {" ".join(words(c.name)): c.name for c in s.columns}, []
    s.notes = {}
    for name, note in read_notes(notes).items() if notes else ():
        real = name if name in s.by_name else loose.get(" ".join(words(name)))
        family = [real] if real else [c.name for c in s.columns if "#" in name and _alike(c.name) == name]
        for c in family:
            s.notes[c] = note
        if not family:
            unknown.append(name)
    return unknown
