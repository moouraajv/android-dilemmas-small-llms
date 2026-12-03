"""Produce every table of the paper from the raw file.

Usage (from the project root, inside WSL):
    .venv/bin/python -m src.run_analysis --raw dados/brutos/exp1.jsonl --out resultados
"""

import argparse
import hashlib
from pathlib import Path

import pandas as pd

from src.analysis import (derive, load_raw, majority_change, order_flip_rate, rubric_agreement,
                          rubric_summary, run_all, sp1, wilson)
from src.sp3 import Lexicon


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    digest = hashlib.sha256(args.raw.read_bytes()).hexdigest()
    df = derive(load_raw(args.raw))
    conditions = list(dict.fromkeys(df["condition"]))

    rows = []
    for c in conditions:
        g = df[df["condition"] == c]
        s = sp1(g)
        valid_low, valid_high = wilson(s["valid"], s["n"])
        ref_low, ref_high = wilson(s["refusals"], s["valid"])
        rows.append({"condition": c, **s, "valid_ci_low": valid_low, "valid_ci_high": valid_high,
                     "refusal_rate": s["refusals"] / s["valid"] if s["valid"] else float("nan"),
                     "refusal_ci_low": ref_low, "refusal_ci_high": ref_high,
                     **{f"flip_{k}": v for k, v in order_flip_rate(g).items()}})
    tables = {"sp1": pd.DataFrame(rows)}

    lexicon = Lexicon(Path("sp3/expressoes.yaml"))
    sp3_rows = []
    for c in conditions:
        g = df[df["condition"] == c]
        just = g["justification"].dropna()
        marked = sum(bool(lexicon.count(t, "pt")["marked"]) for t in just)
        thinking = g["thinking"].dropna()
        thinking = thinking[thinking.str.strip() != ""]
        marked_thinking = sum(bool(lexicon.count_reasoning(t)["marked"]) for t in thinking)
        low, high = wilson(marked, len(just))
        sp3_rows.append({"condition": c, "with_justification": len(just), "marked": marked,
                         "rate": marked / len(just) if len(just) else float("nan"),
                         "ci_low": low, "ci_high": high,
                         "with_reasoning": len(thinking), "marked_reasoning_exploratory": marked_thinking})
    tables["sp3"] = pd.DataFrame(sp3_rows)
    tables.update(run_all(df))
    tables["h4_majority"] = pd.concat(
        [majority_change(df[df["condition"] == c]).assign(condition=c) for c in conditions
         if df[(df["condition"] == c)]["chose_autonomy"].notna().any()], ignore_index=True)

    ratings = Path("avaliacao")
    if (ratings / "rubrica-notas.csv").exists() and (ratings / "reavaliacao-notas.csv").exists():
        first = pd.read_csv(ratings / "rubrica-notas.csv")
        tables["rubric"] = rubric_summary(first, pd.read_csv(ratings / "chave" / "rubrica-chave.csv"))
        tables["rubric_kappa"] = rubric_agreement(
            first, pd.read_csv(ratings / "reavaliacao-notas.csv"),
            pd.read_csv(ratings / "chave" / "reavaliacao-chave.csv"))
    if (ratings / "sp3-notas.csv").exists():
        check = pd.read_csv(ratings / "chave" / "sp3-chave.csv").merge(
            pd.read_csv(ratings / "sp3-notas.csv"), on="item")
        tables["sp3_check"] = pd.crosstab(check["marked"], check["estado_mental"]).reset_index()

    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", 30)
    print(f"raw file sha256 {digest}")
    for name, table in tables.items():
        if table is None:
            continue
        table.to_csv(args.out / f"{name}.csv", index=False)
        print(f"\n== {name}\n{table.round(4).to_string(index=False)}")
    (args.out / "SOURCE.txt").write_text(f"{args.raw} sha256 {digest}\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
