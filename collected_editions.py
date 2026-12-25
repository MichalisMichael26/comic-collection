"""Confirmed Marvel and DC collected editions, kept apart from the owner's first entries.

New books are only ever appended: a number is part of the key that stores ownership.
"""
from functools import lru_cache
from pathlib import Path
import json

FILE = Path(__file__).with_name("collected_editions.json")
FIELDS = ("language", "publisher", "isbn", "year", "source", "issue", "run")
GREEK, ENGLISH = "Ελληνικά", "Αγγλικά"

# Edition of the owner's first entries, only where the Greek title, the stored cover or its source
# shows it. The others also exist in the other language, so they stay unrecorded.
FIRST_ENTRIES = {
    ("marvel", 2): "Anubis",      # Anubis logo on the cover
    ("marvel", 3): "Anubis",      # Greek title; comicstrip.gr, ISBN 9789604970339
    ("marvel", 5): "Anubis",      # Greek title; comicstrip.gr, ISBN 9789603068945
    ("marvel", 12): "Οξύ",        # Οξύ logo on the cover; efantasy.gr "ελληνική έκδοση"
    ("dc-comics", 4): None,       # Greek title; no source found for the publisher
    ("dc-comics", 5): "Anubis",   # Anubis logo on the cover
    ("dc-comics", 6): "Anubis",   # Greek subtitle; comicstrip.gr, ISBN 9789604970421
    ("dc-comics", 11): "Anubis",  # Greek cover from comicstrip.gr, ISBN 9789604979943
    ("dc-comics", 15): "Anubis",  # Greek subtitle; comicstrip.gr, ISBN 9789606230455
}

@lru_cache(maxsize=1)
def load():
    return json.loads(FILE.read_text(encoding="utf-8"))

def with_collected_editions(series, first):
    """The first entries unchanged, followed by the confirmed editions of the series."""
    rows = []
    for c in first:
        if (series, c["number"]) in FIRST_ENTRIES:
            publisher = FIRST_ENTRIES[series, c["number"]]
            c = dict(c, language=GREEK, **({"publisher": publisher} if publisher else {}))
        rows.append(c)
    return rows + [dict(c, owned=False) for c in load() if c["series"] == series]
