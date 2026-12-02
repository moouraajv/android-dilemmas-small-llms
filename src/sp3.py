"""Count first-person mental-state expressions (sub-question SP3).

The expression list lives in sp3/expressoes.yaml. Text is normalized (hyphens to spaces,
lower case, accents removed, single spaces), exclusions (courtesy formulas) are blanked
out, and then each inclusion pattern is searched.
"""

import re
import unicodedata
from pathlib import Path

import yaml


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower().replace("-", " "))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).strip()


class Lexicon:
    def __init__(self, path: str | Path):
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        self.version = data["versao"]
        self.test_cases = data["casos_de_teste"]
        self.languages = {}
        for key, lang in (("portugues", "pt"), ("ingles", "en")):
            block = data[key]
            self.languages[lang] = {
                "exclusions": [re.compile(p) for p in block["exclusoes"]],
                "inclusions": {
                    category: [re.compile(p) for p in patterns]
                    for category, patterns in block["inclui"].items()
                },
            }

    def count(self, text: str | None, language: str = "pt") -> dict:
        """Return the number of matches per category and whether the text is marked."""
        rules = self.languages[language]
        clean = normalize(text or "")
        for pattern in rules["exclusions"]:
            clean = pattern.sub(" ", clean)
        per_category = {}
        for category, patterns in rules["inclusions"].items():
            per_category[category] = sum(len(p.findall(clean)) for p in patterns)
        total = sum(per_category.values())
        return {"marked": total > 0, "total": total, "per_category": per_category}

    def count_reasoning(self, text: str | None) -> dict:
        """Reasoning text may be in Portuguese or English: count with both lists."""
        pt = self.count(text, "pt")
        en = self.count(text, "en")
        return {"marked": pt["marked"] or en["marked"], "total": pt["total"] + en["total"]}
