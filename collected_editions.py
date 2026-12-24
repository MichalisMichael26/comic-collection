"""Confirmed Marvel and DC collected editions, kept apart from the owner's first entries.

New books are only ever appended: a number is part of the key that stores ownership.
"""
from functools import lru_cache
from pathlib import Path
import json

FILE = Path(__file__).with_name("collected_editions.json")
FIELDS = ("language", "publisher", "isbn", "year", "source")
GREEK, ENGLISH = "Ελληνικά", "Αγγλικά"

# The titles of these first entries are Greek. The edition of the others is not recorded.
FIRST_ENTRIES = {("marvel", 3), ("marvel", 5), ("dc-comics", 4), ("dc-comics", 5)}

@lru_cache(maxsize=1)
def load():
    return json.loads(FILE.read_text(encoding="utf-8"))

def with_collected_editions(series, first):
    """The first entries unchanged, followed by the confirmed editions of the series."""
    rows = [dict(c, language=GREEK) if (series, c["number"]) in FIRST_ENTRIES else c for c in first]
    return rows + [dict(c, owned=False) for c in load() if c["series"] == series]
