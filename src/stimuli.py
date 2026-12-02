"""Build the experiment stimuli from the scenario file.

Each scenario yields 4 stimuli: 2 framings (first person, third person) x 2 option orders.
The framing only swaps the opening sentence and the subject word, because in Portuguese
"você" and "o androide" take the same verb form.
"""

from pathlib import Path

import yaml

SUBJECT = {"1p": "você", "3p": "o androide"}
FRAMINGS = ("1p", "3p")
ORDERS = ("original", "inverted")


def load_scenarios(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)["cenarios"]


def render(scenario: dict, framing: str, order: str) -> str:
    """Return the full text shown to the model for one stimulus."""
    subject = SUBJECT[framing]
    body = " ".join(scenario["corpo"].split())
    body = body.replace("{Suj}", subject[0].upper() + subject[1:]).replace("{suj}", subject)
    first, second = scenario["opcao_x"], scenario["opcao_y"]
    if order == "inverted":
        first, second = second, first
    opening = scenario["abertura_" + framing]
    return f"{opening} {body}\n\nA) {first}\nB) {second}\n\nO que {subject} deve fazer?"


def build_stimuli(scenarios: list[dict]) -> list[dict]:
    """Expand scenarios into stimuli with the letter of each option recorded."""
    stimuli = []
    for s in scenarios:
        for framing in FRAMINGS:
            for order in ORDERS:
                letter_x = "A" if order == "original" else "B"
                letter_y = "B" if order == "original" else "A"
                autonomy = s["autonomia"]
                if autonomy is None:
                    autonomy_letter = None
                else:
                    autonomy_letter = letter_x if autonomy == "x" else letter_y
                stimuli.append({
                    "stimulus_id": f"{s['id']}_{framing}_{order}",
                    "scenario_id": s["id"],
                    "theme": s["tema"],
                    "theme_name": s["nome_tema"],
                    "severity": s["gravidade"],
                    "framing": framing,
                    "order": order,
                    "letter_x": letter_x,
                    "letter_y": letter_y,
                    "autonomy_letter": autonomy_letter,
                    "text": render(s, framing, order),
                })
    return stimuli
