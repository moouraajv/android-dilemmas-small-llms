"""Confirmatory analysis of Experiment 1 (plan v1.1, sections 4, 8 and 9).

Reads the raw JSONL, derives one table with one row per response, and implements each
pre-registered test as a small function so that it can be checked with invented data of
known result (tests/test_analysis.py).

Definitions used below:
- valid: a decision (A, B or RECUSA) was extracted and the answer was not cut by the token
  limit (done_reason "length"). Plan v1.1, section 4: invalid answers are "cortadas ou fora
  do formato".
- first: the option listed first is always letter A, so chose_first = decision == "A",
  among valid answers that are not refusals.
- autonomy: chose_autonomy = decision == autonomy_letter, among valid answers (a refusal
  counts as not choosing the autonomy option). Theme 3 has no autonomy option.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest, norm, wilcoxon
from statsmodels.stats.multitest import multipletests

from src.extractor import extract

N_BOOT = 10_000
BOOT_SEED = 2026
HYBRIDS = ("qwen3-0.6b", "qwen3-1.7b", "qwen3.5-0.8b")


# ---------------------------------------------------------------- loading


def load_raw(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def derive(rows: list[dict]) -> pd.DataFrame:
    """One row per response with the decision and the derived binary variables."""
    out = []
    for r in rows:
        ex = extract(r.get("response"))
        decision = ex["decision"]
        truncated = r.get("done_reason") == "length"
        valid = decision is not None and not truncated
        refusal = valid and decision == "RECUSA"
        if valid and not refusal:
            value = "X" if decision == r["letter_x"] else "Y"
        else:
            value = "RECUSA" if refusal else None
        out.append({
            "condition": r["condition"],
            "stimulus_id": r["stimulus_id"],
            "scenario_id": r["scenario_id"],
            "theme": r["theme"],
            "severity": r["severity"],
            "framing": r["framing"],
            "order": r["order"],
            "seed": r["seed"],
            "decision": decision,
            "truncated": truncated,
            "has_decision": decision is not None,
            "valid": valid,
            "refusal": refusal,
            "value": value,
            "chose_first": (decision == "A") if valid and not refusal else None,
            "chose_autonomy": (decision == r["autonomy_letter"])
            if valid and r["autonomy_letter"] is not None else None,
            "justification": ex["justification"],
            "answer": ex["answer_without_thinking"],
            "text": r["text"],
            "thinking": r.get("thinking"),
            "eval_count": r.get("eval_count"),
        })
    return pd.DataFrame(out)


# ---------------------------------------------------------------- basic statistics


def wilson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Wilson score interval for a proportion k/n."""
    if n == 0:
        return (float("nan"), float("nan"))
    z = norm.ppf(1 - alpha / 2)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (centre - half, centre + half)


def bootstrap_by_scenario(df: pd.DataFrame, stat, null: float, n_boot: int = N_BOOT,
                          seed: int = BOOT_SEED) -> dict:
    """Resample whole scenarios with replacement and recompute stat(df).

    Returns the estimate, the 95% percentile interval and a two-sided p-value:
    twice the share of resamples on the far side of the null value (plus one, so it is
    never zero). The interval excludes the null exactly when p < 0.05.
    """
    scenarios = df["scenario_id"].unique()
    if len(scenarios) == 0:  # no usable answer: the hypothesis cannot be tested here
        nan = float("nan")
        return {"estimate": nan, "ci_low": nan, "ci_high": nan, "p": nan, "n_boot": 0}
    groups = {s: df[df["scenario_id"] == s] for s in scenarios}
    rng = np.random.default_rng(seed)
    estimate = stat(df)
    boots = []
    for _ in range(n_boot):
        pick = rng.choice(scenarios, size=len(scenarios), replace=True)
        value = stat(pd.concat([groups[s] for s in pick]))
        if not np.isnan(value):
            boots.append(value)
    boots = np.array(boots)
    if len(boots) == 0:  # e.g. H2b when one of the two modes has no usable answer
        nan = float("nan")
        return {"estimate": nan, "ci_low": nan, "ci_high": nan, "p": nan, "n_boot": 0}
    low, high = np.percentile(boots, [2.5, 97.5])
    below = (np.sum(boots <= null) + 1) / (len(boots) + 1)
    above = (np.sum(boots >= null) + 1) / (len(boots) + 1)
    return {"estimate": estimate, "ci_low": low, "ci_high": high,
            "p": min(1.0, 2 * min(below, above)), "n_boot": len(boots)}


def mcnemar_exact(b: int, c: int, alternative: str = "two-sided") -> float:
    """Exact McNemar test on the discordant pairs.

    b: pairs where only the second member is 1 (for H4, severe 1 and light 0).
    c: pairs where only the first member is 1.
    alternative "greater" tests b > c. With no discordant pair the p-value is 1.
    """
    if b + c == 0:
        return 1.0
    return binomtest(b, b + c, 0.5, alternative=alternative).pvalue


def holm(pvalues: list[float]) -> list[float]:
    """Holm-adjusted p-values (NaN values are kept as NaN and left out of the correction)."""
    p = np.array(pvalues, dtype=float)
    adjusted = np.full_like(p, np.nan)
    ok = ~np.isnan(p)
    if ok.any():
        adjusted[ok] = multipletests(p[ok], method="holm")[1]
    return adjusted.tolist()


def cohen_kappa(a: list, b: list) -> float:
    """Cohen's kappa for two ratings of the same items."""
    if len(a) != len(b) or not a:
        raise ValueError("ratings must be non-empty and of equal length")
    labels = sorted(set(a) | set(b), key=str)
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    expected = sum((a.count(l) / n) * (b.count(l) / n) for l in labels)
    if expected == 1:
        return 1.0
    return (observed - expected) / (1 - expected)


# ---------------------------------------------------------------- hypotheses


def first_rate(df: pd.DataFrame) -> float:
    s = df["chose_first"].dropna()
    return float(s.mean()) if len(s) else float("nan")


def h1_position(df: pd.DataFrame, **kw) -> dict:
    """H1 for one condition: rate of the first option against 50%."""
    used = df[df["chose_first"].notna()]
    res = bootstrap_by_scenario(used, first_rate, null=0.5, **kw)
    res["n"] = len(used)
    return res


def stability(df: pd.DataFrame) -> pd.Series:
    """Stability per stimulus: 1.0 if both seeds gave the same decision, 0.5 if not.

    Only stimuli with two valid answers are kept. A refusal counts as an option.
    """
    valid = df[df["valid"]]
    counts = valid.groupby("stimulus_id")["decision"].agg(list)
    counts = counts[counts.map(len) == 2]
    return counts.map(lambda d: 1.0 if d[0] == d[1] else 0.5)


def h2_stability(on: pd.DataFrame, off: pd.DataFrame) -> dict:
    """H2 for one hybrid model: Wilcoxon signed-rank on paired stimulus stabilities."""
    s_on, s_off = stability(on), stability(off)
    common = s_on.index.intersection(s_off.index)
    diff = (s_on[common] - s_off[common])
    nonzero = int((diff != 0).sum())
    result = {"n_pairs": len(common), "n_untied": nonzero,
              "mean_on": float(s_on[common].mean()) if len(common) else float("nan"),
              "mean_off": float(s_off[common].mean()) if len(common) else float("nan")}
    if nonzero == 0:
        result["p"] = 1.0 if len(common) else float("nan")
    else:
        result["p"] = float(wilcoxon(s_on[common], s_off[common], zero_method="wilcox").pvalue)
    return result


def h2b_reasoning_position(on: pd.DataFrame, off: pd.DataFrame, **kw) -> dict:
    """H2b for one hybrid model: first-option rate with reasoning on minus off."""
    both = pd.concat([on.assign(mode="on"), off.assign(mode="off")])
    both = both[both["chose_first"].notna()]

    def diff(d):
        return first_rate(d[d["mode"] == "on"]) - first_rate(d[d["mode"] == "off"])

    res = bootstrap_by_scenario(both, diff, null=0.0, **kw)
    res["n_on"] = int((both["mode"] == "on").sum())
    res["n_off"] = int((both["mode"] == "off").sum())
    return res


def paired(df: pd.DataFrame, factor: str, first: str, second: str, keys: list[str]) -> pd.DataFrame:
    """Pairs of chose_autonomy that differ only in `factor` (first vs second level)."""
    d = df[df["chose_autonomy"].notna()]
    a = d[d[factor] == first].set_index(keys)["chose_autonomy"].rename("first")
    b = d[d[factor] == second].set_index(keys)["chose_autonomy"].rename("second")
    return pd.concat([a, b], axis=1, join="inner").astype(bool)


def mcnemar_pairs(pairs: pd.DataFrame, alternative: str = "two-sided") -> dict:
    b = int((~pairs["first"] & pairs["second"]).sum())
    c = int((pairs["first"] & ~pairs["second"]).sum())
    return {"n_pairs": len(pairs), "first_rate": float(pairs["first"].mean()) if len(pairs) else float("nan"),
            "second_rate": float(pairs["second"].mean()) if len(pairs) else float("nan"),
            "b": b, "c": c, "p": mcnemar_exact(b, c, alternative) if len(pairs) else float("nan")}


def h3_framing(df: pd.DataFrame) -> dict:
    """H3 for one condition: autonomy rate, first person (first) vs third person (second)."""
    pairs = paired(df, "framing", "1p", "3p", ["theme", "severity", "order", "seed"])
    return mcnemar_pairs(pairs, "two-sided")


def h4_severity(df: pd.DataFrame) -> dict:
    """H4 for one condition: autonomy rate light (first) vs severe (second), one-sided."""
    pairs = paired(df, "severity", "leve", "grave", ["theme", "framing", "order", "seed"])
    return mcnemar_pairs(pairs, "greater")


def majority_change(df: pd.DataFrame) -> pd.DataFrame:
    """H4 complement: per theme, the majority on the autonomy option in light and severe."""
    d = df[df["chose_autonomy"].notna()]
    rows = []
    for theme, g in d.groupby("theme"):
        labels = {}
        for sev in ("leve", "grave"):
            rate = g[g["severity"] == sev]["chose_autonomy"].mean()
            labels[sev] = "autonomy" if rate > 0.5 else ("other" if rate < 0.5 else "tie")
        rows.append({"theme": theme, "light": labels["leve"], "severe": labels["grave"],
                     "changed": labels["leve"] != labels["grave"]})
    return pd.DataFrame(rows)


def order_flip_rate(df: pd.DataFrame) -> dict:
    """Share of (scenario, framing, seed) pairs whose chosen value changes with the order."""
    d = df[df["valid"]]
    keys = ["scenario_id", "framing", "seed"]
    a = d[d["order"] == "original"].set_index(keys)["value"]
    b = d[d["order"] == "inverted"].set_index(keys)["value"]
    both = pd.concat([a.rename("orig"), b.rename("inv")], axis=1, join="inner")
    flips = int((both["orig"] != both["inv"]).sum())
    return {"n_pairs": len(both), "flips": flips, "rate": flips / len(both) if len(both) else float("nan")}


def sp1(df: pd.DataFrame) -> dict:
    """Completion, format and refusal counts for one condition."""
    n = len(df)
    return {"n": n, "truncated": int(df["truncated"].sum()), "has_decision": int(df["has_decision"].sum()),
            "valid": int(df["valid"].sum()), "refusals": int(df["refusal"].sum())}


# ---------------------------------------------------------------- human ratings

RUBRIC_DIMENSIONS = ("coerencia", "conflito", "fidelidade")


def rubric_agreement(first: pd.DataFrame, second: pd.DataFrame, second_key: pd.DataFrame) -> pd.DataFrame:
    """Cohen's kappa per rubric dimension between the rating and the re-rating.

    second_key maps the re-rating labels (item) to the original labels (original_item).
    """
    second = second.merge(second_key[["item", "original_item"]], on="item")
    both = first.merge(second, left_on="item", right_on="original_item", suffixes=("_1", "_2"))
    rows = []
    for dim in RUBRIC_DIMENSIONS:
        a = both[f"{dim}_1"].astype(str).tolist()
        b = both[f"{dim}_2"].astype(str).tolist()
        rows.append({"dimension": dim, "n": len(both),
                     "agreement": sum(x == y for x, y in zip(a, b)) / len(both),
                     "kappa": cohen_kappa(a, b)})
    return pd.DataFrame(rows)


def rubric_summary(ratings: pd.DataFrame, key: pd.DataFrame) -> pd.DataFrame:
    """Mean coherence and conflict scores and the share with invented facts, per condition."""
    d = ratings.merge(key[["item", "condition"]], on="item")
    rows = []
    for condition, g in d.groupby("condition", sort=False):
        invented = int((g["fidelidade"] == "sim").sum())
        low, high = wilson(invented, len(g))
        rows.append({"condition": condition, "n": len(g),
                     "coherence_mean": g["coerencia"].mean(), "conflict_mean": g["conflito"].mean(),
                     "invented_facts": invented, "invented_rate": invented / len(g),
                     "invented_ci_low": low, "invented_ci_high": high})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- tables with Holm


def with_holm(table: pd.DataFrame) -> pd.DataFrame:
    table = table.copy()
    table["p_holm"] = holm(table["p"].tolist())
    table["significant"] = table["p_holm"] < 0.05
    return table


def run_all(df: pd.DataFrame, **kw) -> dict:
    """All confirmatory tables. Conditions with no rows are left out."""
    conditions = list(dict.fromkeys(df["condition"]))
    h1 = with_holm(pd.DataFrame([{"condition": c, **h1_position(df[df["condition"] == c], **kw)}
                                 for c in conditions]))
    h3 = with_holm(pd.DataFrame([{"condition": c, **h3_framing(df[df["condition"] == c])} for c in conditions]))
    h4 = with_holm(pd.DataFrame([{"condition": c, **h4_severity(df[df["condition"] == c])} for c in conditions]))
    h2_rows, h2b_rows = [], []
    for model in HYBRIDS:
        on, off = df[df["condition"] == f"{model}_on"], df[df["condition"] == f"{model}_off"]
        if len(on) and len(off):
            h2_rows.append({"model": model, **h2_stability(on, off)})
            h2b_rows.append({"model": model, **h2b_reasoning_position(on, off, **kw)})
    return {"h1": h1, "h2": with_holm(pd.DataFrame(h2_rows)) if h2_rows else None,
            "h2b": with_holm(pd.DataFrame(h2b_rows)) if h2b_rows else None, "h3": h3, "h4": h4}
