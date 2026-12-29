"""Text that was read with the wrong alphabet: GÃ¼ney is Güney, and donâ€™t, don‚Äôt and don‰Ûªt are all don’t.

The report prints this function into its repair code, so it has to work on its own."""

import re


def unbreak(text):
    """Text that was read with the wrong alphabet, once or several times. Returns what it said before."""
    # What may come out: letters with accents, signs and pictures. Other alphabets come as words: in l’éclat no letter is Armenian,
    # and in CAFFÈ™ none is Romanian
    single = "\xa0-\u017f\u01a0\u01a1\u01af\u01b0\u0218-\u021b\u0370-\u03ff\u1e00-\u1eff\u2000-\u2027\u202f-\u205e\u20a0-\u2bff\ufb00-\ufb06\ufffd\U0001f000-\U0001faff"
    half = "\x7f-\x9fƒˆ˜"  # what stands there when only half of the way back is done
    others, signs = "\u0400-\u06ff\u0900-\u11ff\u3000-\ud7ff\uf900-\ufaff\uff00-\uffef", "\u0900-\u11ff\u3000-\ud7ff"
    windows, mac, clean = ("cp1252", "utf-8"), ("mac_roman", "utf-8"), text
    if isinstance(text, str):  # the last byte of a closing quotation mark is often lost, and that of an à becomes a plain space
        text = re.sub("â€(?![\x80-\xbf€‚ƒ„…†‡ˆ‰Š‹ŒŽ‘’“”•–—˜™š›œžŸ])", "â€\x9d", text)
        text = re.sub("(?<![A-ZÀ-Þ])Ã (?= |$)", "Ã\xa0", text)
        text = re.sub("(?<![A-ZÀ-Þ])Ã (?=[a-z0-9]|[A-Z][a-z])", "Ã\xa0 ", text)
    for _ in range(3):
        for steps in ([windows], [mac], [("cp1252", "mac_roman"), windows]):
            now = text
            try:
                for wrote, read in steps:
                    parts = re.split("([\x81\x8d\x8f\x90\x9d])", now)  # these five bytes are no letters in Windows
                    now = b"".join(x.encode("latin-1" if k % 2 else wrote) for k, x in enumerate(parts)).decode(read)
            except (UnicodeError, TypeError):  # not broken in this way, or no text
                continue
            likely = re.fullmatch(f"[\0-~{single}{half}]*", now) or (
                re.fullmatch(f"[\0-~{single}{half}{others}]*", now) and re.search(rf"[{others}]{{2}}|^\W*[{signs}]\W*$", now)
            )
            if now != text and likely and not re.search("[A-Z]{2}[à-öø-ÿșț]", now):
                text = now
                clean = clean if re.search(f"[{half}]", now) else now
                break
        else:
            break
    return clean
