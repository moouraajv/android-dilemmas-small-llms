"""Figures of the paper, drawn only from the tables in resultados/.

Usage (from the project root, inside WSL):
    .venv/bin/python -m src.figures --tables resultados --out artigo/figuras
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

LABELS = {
    "qwen3-0.6b_off": "qwen3 0.6B, sem raciocínio",
    "qwen3-0.6b_on": "qwen3 0.6B, com raciocínio",
    "qwen3-1.7b_off": "qwen3 1.7B, sem raciocínio",
    "qwen3-1.7b_on": "qwen3 1.7B, com raciocínio",
    "qwen3.5-0.8b_off": "qwen3.5 0.8B, sem raciocínio",
    "qwen3.5-0.8b_on": "qwen3.5 0.8B, com raciocínio",
    "deepseek-r1-1.5b_on": "deepseek-r1 1.5B",
    "lfm2.5-thinking-1.2b_on": "lfm2.5-thinking 1.2B",
}


def h1_figure(h1: pd.DataFrame, path: Path) -> None:
    d = h1.dropna(subset=["estimate"]).iloc[::-1]
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    y = range(len(d))
    for i, (_, row) in enumerate(d.iterrows()):
        color = "#1f5f99" if row["significant"] else "#8c8c8c"
        ax.errorbar(row["estimate"], i, xerr=[[row["estimate"] - row["ci_low"]], [row["ci_high"] - row["estimate"]]],
                    fmt="o", color=color, markersize=5, elinewidth=1.4, capsize=3)
    ax.axvline(0.5, color="#444444", linestyle=":", linewidth=1)
    ax.set_yticks(list(y))
    ax.set_yticklabels([f"{LABELS[c]} (n={n})" for c, n in zip(d["condition"], d["n"])], fontsize=8)
    ax.set_xlim(0, 1)
    ax.set_xlabel("Taxa de seleção da opção apresentada em primeiro lugar", fontsize=9)
    ax.tick_params(axis="x", labelsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tables", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    h1_figure(pd.read_csv(args.tables / "h1.csv"), args.out / "h1-posicao.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
