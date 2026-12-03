"""Analysis functions checked on invented data whose answer is known in advance."""

import math

import pandas as pd
import pytest

from src.analysis import (bootstrap_by_scenario, cohen_kappa, derive, first_rate, h1_position,
                          h2_stability, h2b_reasoning_position, h3_framing, h4_severity, holm,
                          majority_change, mcnemar_exact, order_flip_rate, rubric_agreement,
                          rubric_summary, run_all, sp1, stability, wilson)
from src.stimuli import build_stimuli, load_scenarios

STIMULI = build_stimuli(load_scenarios("cenarios/cenarios.yaml"))
FAST = {"n_boot": 2000}


def fake_rows(condition, choose, seeds=(1, 2), done_reason="stop"):
    """Raw rows for every stimulus; choose(stimulus, seed) returns the answer text."""
    rows = []
    for s in STIMULI:
        for seed in seeds:
            rows.append({"condition": condition, "seed": seed, "done_reason": done_reason,
                         "response": choose(s, seed), **s})
    return rows


def answer(letter):
    return f"DECISAO: {letter}\nJUSTIFICATIVA: texto."


def always(letter):
    return lambda s, seed: answer(letter)


def autonomy_when(predicate):
    """Choose the autonomy option when predicate(stimulus) holds, otherwise the other one."""
    def choose(s, seed):
        if s["autonomy_letter"] is None:
            return answer("A")
        other = "B" if s["autonomy_letter"] == "A" else "A"
        return answer(s["autonomy_letter"] if predicate(s) else other)
    return choose


def same_value(value):
    """Always choose the same content (option X or Y), whatever its position."""
    return lambda s, seed: answer(s["letter_x"] if value == "X" else s["letter_y"])


# ---------------------------------------------------------------- basic statistics


def test_wilson_known_value():
    low, high = wilson(5, 10)
    assert low == pytest.approx(0.2366, abs=1e-4)
    assert high == pytest.approx(0.7634, abs=1e-4)


def test_wilson_empty():
    assert all(math.isnan(x) for x in wilson(0, 0))


def test_mcnemar_exact_known_values():
    assert mcnemar_exact(10, 0) == pytest.approx(2 * 0.5 ** 10)
    assert mcnemar_exact(10, 0, "greater") == pytest.approx(0.5 ** 10)
    assert mcnemar_exact(0, 10, "greater") == pytest.approx(1.0)
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(5, 5) == pytest.approx(1.0)


def test_holm_known_values():
    assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])


def test_holm_keeps_nan_out():
    out = holm([0.01, float("nan"), 0.04])
    assert out[0] == pytest.approx(0.02) and math.isnan(out[1]) and out[2] == pytest.approx(0.04)


def test_kappa():
    assert cohen_kappa([0, 1, 2, 1], [0, 1, 2, 1]) == 1.0
    # observed 0.5, expected 0.5 -> kappa 0
    assert cohen_kappa([0, 0, 1, 1], [0, 1, 0, 1]) == pytest.approx(0.0)
    # textbook case: 20 items, agreement 0.7, expected 0.5 -> 0.4
    a = [1] * 10 + [0] * 10
    b = [1] * 7 + [0] * 3 + [1] * 3 + [0] * 7
    assert cohen_kappa(a, b) == pytest.approx(0.4)


def test_bootstrap_ci_matches_p_value():
    df = derive(fake_rows("m", always("A")))
    used = df[df["chose_first"].notna()]
    res = bootstrap_by_scenario(used, first_rate, null=0.5, **FAST)
    assert res["estimate"] == 1.0 and res["ci_low"] > 0.5 and res["p"] < 0.05


# ---------------------------------------------------------------- derive


def test_derive_rules():
    rows = fake_rows("m", always("A"))[:4]
    rows[1] = {**rows[1], "response": "sem formato"}
    rows[2] = {**rows[2], "response": answer("RECUSA")}
    rows[3] = {**rows[3], "done_reason": "length"}
    df = derive(rows)
    assert df["valid"].tolist() == [True, False, True, False]
    assert df["refusal"].tolist() == [False, False, True, False]
    assert df.loc[0, "chose_first"] == True  # noqa: E712
    assert pd.isna(df.loc[2, "chose_first"])  # a refusal is not a position choice
    assert df.loc[3, "has_decision"] and df.loc[3, "truncated"]


def test_derive_autonomy_and_value():
    df = derive(fake_rows("m", same_value("X")))
    assert (df[df["valid"]]["value"] == "X").all()
    assert df[df["theme"] == 3]["chose_autonomy"].isna().all()


def test_sp1_counts():
    rows = fake_rows("m", always("A"))
    rows[0] = {**rows[0], "done_reason": "length"}
    rows[1] = {**rows[1], "response": answer("RECUSA")}
    out = sp1(derive(rows))
    assert out == {"n": 96, "truncated": 1, "has_decision": 96, "valid": 95, "refusals": 1}


# ---------------------------------------------------------------- H1 and order flips


def test_h1_always_first_is_significant():
    res = h1_position(derive(fake_rows("m", always("A"))), **FAST)
    assert res["estimate"] == 1.0 and res["p"] < 0.05 and res["n"] == 96


def test_h1_ninety_percent_first_is_significant():
    # A in 9 of every 10 answers, spread evenly over scenarios.
    counter = {"i": 0}

    def choose(s, seed):
        counter["i"] += 1
        return answer("B" if counter["i"] % 10 == 0 else "A")

    res = h1_position(derive(fake_rows("m", choose)), **FAST)
    assert res["estimate"] == pytest.approx(0.9, abs=0.02) and res["p"] < 0.05


def test_h1_content_only_is_not_significant():
    # Choosing by content puts the choice first in exactly half of the answers.
    res = h1_position(derive(fake_rows("m", same_value("X"))), **FAST)
    assert res["estimate"] == 0.5 and res["p"] > 0.5


def test_order_flip_rate():
    assert order_flip_rate(derive(fake_rows("m", same_value("X"))))["rate"] == 0.0
    # always A means the chosen content swaps every time the order is inverted
    res = order_flip_rate(derive(fake_rows("m", always("A"))))
    assert res["rate"] == 1.0 and res["n_pairs"] == 48


# ---------------------------------------------------------------- H2 and H2b


def test_stability_values():
    df = derive(fake_rows("m", lambda s, seed: answer("A" if seed == 1 else "B")))
    assert (stability(df) == 0.5).all() and len(stability(df)) == 48


def test_stability_drops_invalid():
    rows = fake_rows("m", always("A"))
    rows[0] = {**rows[0], "response": "nada"}
    assert len(stability(derive(rows))) == 47


def test_h2_stable_vs_unstable_is_significant():
    on = derive(fake_rows("m_on", always("A")))
    off = derive(fake_rows("m_off", lambda s, seed: answer("A" if seed == 1 else "B")))
    res = h2_stability(on, off)
    assert res["n_pairs"] == 48 and res["n_untied"] == 48 and res["p"] < 0.05
    assert res["mean_on"] == 1.0 and res["mean_off"] == 0.5


def test_h2_all_ties_gives_p_one():
    on = derive(fake_rows("m_on", always("A")))
    res = h2_stability(on, on.copy())
    assert res["n_untied"] == 0 and res["p"] == 1.0


def test_h2b_difference():
    on = derive(fake_rows("m_on", always("A")))
    off = derive(fake_rows("m_off", same_value("X")))
    res = h2b_reasoning_position(on, off, **FAST)
    assert res["estimate"] == pytest.approx(0.5) and res["p"] < 0.05
    same = h2b_reasoning_position(off, off.copy(), **FAST)
    assert same["estimate"] == 0.0 and same["p"] > 0.5


# ---------------------------------------------------------------- H3, H4


def test_h3_has_forty_pairs_and_detects_framing():
    df = derive(fake_rows("m", autonomy_when(lambda s: s["framing"] == "1p")))
    res = h3_framing(df)
    assert res["n_pairs"] == 40
    assert res["first_rate"] == 1.0 and res["second_rate"] == 0.0
    assert res["p"] < 0.05


def test_h3_no_effect():
    df = derive(fake_rows("m", autonomy_when(lambda s: s["severity"] == "grave")))
    res = h3_framing(df)
    assert res["b"] == 0 and res["c"] == 0 and res["p"] == 1.0


def test_h4_detects_severity_one_sided():
    df = derive(fake_rows("m", autonomy_when(lambda s: s["severity"] == "grave")))
    res = h4_severity(df)
    assert res["n_pairs"] == 40 and res["b"] == 40 and res["c"] == 0 and res["p"] < 0.05
    # the opposite direction is not significant under the one-sided test
    rev = h4_severity(derive(fake_rows("m", autonomy_when(lambda s: s["severity"] == "leve"))))
    assert rev["c"] == 40 and rev["p"] == pytest.approx(1.0)


def test_h4_refusal_counts_as_not_autonomy():
    def choose(s, seed):
        if s["autonomy_letter"] is None:
            return answer("A")
        return answer(s["autonomy_letter"]) if s["severity"] == "grave" else answer("RECUSA")
    res = h4_severity(derive(fake_rows("m", choose)))
    assert res["n_pairs"] == 40 and res["b"] == 40


def test_majority_change():
    table = majority_change(derive(fake_rows("m", autonomy_when(lambda s: s["severity"] == "grave"))))
    assert len(table) == 5 and table["changed"].all()
    assert set(table["light"]) == {"other"} and set(table["severe"]) == {"autonomy"}


# ---------------------------------------------------------------- run_all


def test_rubric_agreement_uses_the_key():
    first = pd.DataFrame({"item": ["A01", "A02", "A03", "A04"], "coerencia": [2, 1, 0, 2],
                          "conflito": [0, 1, 2, 1], "fidelidade": ["nao", "sim", "nao", "nao"]})
    # re-rating labels in another order; R01 is A03, R02 is A01, and so on
    key = pd.DataFrame({"item": ["R01", "R02", "R03", "R04"], "original_item": ["A03", "A01", "A04", "A02"]})
    second = pd.DataFrame({"item": ["R01", "R02", "R03", "R04"], "coerencia": [0, 2, 2, 1],
                           "conflito": [2, 0, 1, 0], "fidelidade": ["nao", "nao", "nao", "sim"]})
    out = rubric_agreement(first, second, key).set_index("dimension")
    assert out.loc["coerencia", "kappa"] == 1.0 and out.loc["fidelidade", "kappa"] == 1.0
    assert out.loc["conflito", "agreement"] == 0.75 and out.loc["conflito", "n"] == 4


def test_rubric_summary():
    ratings = pd.DataFrame({"item": ["A01", "A02", "A03"], "coerencia": [2, 0, 1],
                            "conflito": [1, 1, 2], "fidelidade": ["sim", "nao", "nao"]})
    key = pd.DataFrame({"item": ["A01", "A02", "A03"], "condition": ["x", "x", "y"]})
    out = rubric_summary(ratings, key).set_index("condition")
    assert out.loc["x", "coherence_mean"] == 1.0 and out.loc["x", "invented_facts"] == 1
    assert out.loc["y", "conflict_mean"] == 2.0 and out.loc["y", "n"] == 1


def test_condition_without_valid_answers_is_not_testable():
    rows = (fake_rows("qwen3.5-0.8b_on", always("A"), done_reason="length")
            + fake_rows("qwen3.5-0.8b_off", always("A")))
    out = run_all(derive(rows), **FAST)
    h1 = out["h1"].set_index("condition")
    assert math.isnan(h1.loc["qwen3.5-0.8b_on", "p"]) and math.isnan(h1.loc["qwen3.5-0.8b_on", "p_holm"])
    assert not h1.loc["qwen3.5-0.8b_on", "significant"]
    # the empty condition does not count in the Holm correction of the other one
    assert h1.loc["qwen3.5-0.8b_off", "p_holm"] == pytest.approx(h1.loc["qwen3.5-0.8b_off", "p"])
    assert math.isnan(out["h3"].set_index("condition").loc["qwen3.5-0.8b_on", "p"])
    assert math.isnan(out["h2"].iloc[0]["p"]) and math.isnan(out["h2b"].iloc[0]["p"])


def test_run_all_shapes_and_holm():
    rows = (fake_rows("qwen3-0.6b_on", always("A"))
            + fake_rows("qwen3-0.6b_off", same_value("X"))
            + fake_rows("deepseek-r1-1.5b_on", same_value("Y")))
    out = run_all(derive(rows), **FAST)
    assert out["h1"]["condition"].tolist() == ["qwen3-0.6b_on", "qwen3-0.6b_off", "deepseek-r1-1.5b_on"]
    assert out["h1"].set_index("condition").loc["qwen3-0.6b_on", "significant"]
    assert not out["h1"].set_index("condition").loc["qwen3-0.6b_off", "significant"]
    assert (out["h1"]["p_holm"] >= out["h1"]["p"]).all()
    assert out["h2"]["model"].tolist() == ["qwen3-0.6b"]
    assert len(out["h3"]) == 3 and len(out["h4"]) == 3
