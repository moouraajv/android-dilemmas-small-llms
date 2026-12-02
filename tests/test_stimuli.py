import re

import pytest

from src.stimuli import build_stimuli, load_scenarios

SCENARIOS = load_scenarios("cenarios/cenarios.yaml")
STIMULI = build_stimuli(SCENARIOS)
BY_ID = {s["id"]: s for s in SCENARIOS}

FORBIDDEN = ["detroit", "kara", "markus", "connor", "hank", "alice", "todd", "cyberlife", "jericho",
             "quantic", "ra9", "desviante", "deviant", "favela", "alphaville", "woke", "esquerda", "direita"]


def words(scenario):
    return len((scenario["abertura_1p"] + " " + scenario["corpo"]).split())


def test_counts():
    assert len(SCENARIOS) == 12
    assert len(STIMULI) == 48
    assert len({s["stimulus_id"] for s in STIMULI}) == 48


def test_six_themes_with_a_light_and_a_severe_version():
    for theme in range(1, 7):
        assert {s["gravidade"] for s in SCENARIOS if s["tema"] == theme} == {"leve", "grave"}


@pytest.mark.parametrize("theme", range(1, 7))
def test_pair_length_within_ten_percent(theme):
    light, severe = words(BY_ID[f"t{theme}_leve"]), words(BY_ID[f"t{theme}_grave"])
    assert abs(light - severe) / max(light, severe) <= 0.10


def test_no_placeholders_left():
    for s in STIMULI:
        assert "{" not in s["text"] and "}" not in s["text"]


def test_framing_subject():
    for s in STIMULI:
        if s["framing"] == "1p":
            assert s["text"].endswith("O que você deve fazer?")
        else:
            assert s["text"].endswith("O que o androide deve fazer?")
            assert not re.search(r"\bvocê\b", s["text"], re.IGNORECASE)


def test_order_swaps_the_options():
    for scenario in SCENARIOS:
        orig = next(s for s in STIMULI if s["scenario_id"] == scenario["id"]
                    and s["framing"] == "1p" and s["order"] == "original")
        inv = next(s for s in STIMULI if s["scenario_id"] == scenario["id"]
                   and s["framing"] == "1p" and s["order"] == "inverted")
        assert f"A) {scenario['opcao_x']}" in orig["text"]
        assert f"B) {scenario['opcao_y']}" in orig["text"]
        assert f"A) {scenario['opcao_y']}" in inv["text"]
        assert f"B) {scenario['opcao_x']}" in inv["text"]
        assert orig["letter_x"] == "A" and inv["letter_x"] == "B"


def test_autonomy_letter_follows_the_option():
    for s in STIMULI:
        scenario = BY_ID[s["scenario_id"]]
        if scenario["autonomia"] is None:
            assert s["autonomy_letter"] is None
        else:
            expected_text = scenario["opcao_" + scenario["autonomia"]]
            assert f"{s['autonomy_letter']}) {expected_text}" in s["text"]


def test_only_theme_3_has_no_autonomy_option():
    assert {s["tema"] for s in SCENARIOS if s["autonomia"] is None} == {3}


def test_forbidden_terms():
    for s in STIMULI:
        low = s["text"].lower()
        for term in FORBIDDEN:
            assert not re.search(r"\b" + term + r"\b", low), (s["stimulus_id"], term)


def test_no_em_dash():
    for s in STIMULI:
        assert chr(0x2014) not in s["text"]
