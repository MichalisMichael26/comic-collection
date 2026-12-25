import ast
import json
import re
import unittest
from pathlib import Path

import app as application
from translations import ENGLISH

ROOT = Path(__file__).parent
GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")

def visible(html):
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))

class TranslationTests(unittest.TestCase):
    def setUp(self):
        self.client = application.app.test_client()

    def test_every_marked_text_has_an_english_entry(self):
        missing = []
        for path in [*ROOT.glob("static/*.js"), *ROOT.glob("static/*.mjs"), *ROOT.glob("templates/*.html")]:
            source = path.read_text(encoding="utf-8")
            for quoted in re.findall(r"""\b(?:cvT|t)\(("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')\)""", source):
                key = ast.literal_eval(quoted)
                if GREEK.search(key) and key not in ENGLISH:
                    missing.append((path.name, key))
        self.assertEqual(missing, [])

    def test_english_entries_contain_no_greek(self):
        self.assertEqual([k for k, v in ENGLISH.items() if GREEK.search(v) or not v.strip()], [])

    def test_language_choice_controls_archive_legends_museum_and_vault(self):
        for path, english, greek in [
            ("/museum/world-archive", "Choose a country", "Διάλεξε χώρα"),
            ("/museum/legends", "Timeline of legends", "Χρονογραμμή των θρύλων"),
            ("/museum", "Choose your world", "Διάλεξε τον κόσμο σου"),
            ("/vault", "Total comics", "Σύνολο κόμικς"),
            ("/missing", "Your next find.", "Το επόμενο απόκτημα."),
            ("/rare", "Every issue you have marked as rare", "Όσα τεύχη έχεις σημειώσει"),
            ("/cover-quality", "Image source recorded", "Καταγεγραμμένη πηγή εικόνας"),
            ("/category/arkas", "COLLECTION PROGRESS", "ΠΡΟΟΔΟΣ ΣΥΛΛΟΓΗΣ"),
        ]:
            with self.subTest(path=path):
                client = application.app.test_client()  # The choice is kept in a cookie.
                page = client.get(path).get_data(as_text=True)
                self.assertIn('<html lang="en"', page)
                self.assertIn(english, visible(page))
                self.assertNotIn(greek, visible(page))
                page = client.get(path + "?lang=el").get_data(as_text=True)
                self.assertIn('<html lang="el"', page)
                self.assertIn(greek, visible(page))
                self.assertNotIn(english, visible(page))

    def test_browser_dictionary_matches_the_server(self):
        script = self.client.get("/i18n/en.js").get_data(as_text=True)
        self.assertEqual(json.loads(script[script.rindex("(", 0, script.index('{"')) + 1:-2]), ENGLISH)

if __name__ == "__main__":
    unittest.main()
