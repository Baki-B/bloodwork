"""Text that was read with the wrong alphabet: GÃ¼ney is Güney, and donâ€™t, don‚Äôt and don‰Ûªt are all don’t.

The report prints this function into its repair code, so it has to work on its own."""

import unicodedata


def unbreak(text):
    """Text that was read with the wrong alphabet, once or several times. Returns what it said before."""
    windows, mac = ("cp1252", "utf-8"), ("mac_roman", "utf-8")
    for _ in range(3):
        for steps in ([windows], [mac], [("cp1252", "mac_roman"), windows]):
            now = text
            try:
                for wrote, read in steps:
                    now = b"".join(x.encode("latin-1" if x in "\x81\x8d\x8f\x90\x9d" else wrote) for x in now).decode(read)
            except (UnicodeError, TypeError):  # not broken in this way, or no text
                continue
            if now != text and not any(unicodedata.category(x)[0] in "MC" for x in now if x not in text):
                text = now
                break
        else:
            break
    return text
