# Decision stability of small reasoning language models in android dilemmas

Study of how small local language models with explicit reasoning (0.6B to 1.7B parameters, run on a laptop CPU with Ollama) choose between two options in dilemmas about androids in society, and how that choice changes with option order, reasoning on or off, first- or third-person framing, and the severity of the consequence.

Course project for the Artificial Intelligence course (Analysis and Systems Development, Faculdade Católica Imaculada Conceição do Recife), 2026. The scenarios are original texts in Portuguese, inspired by themes of the video game Detroit: Become Human (Quantic Dream, 2018); no text, character, place or scene from the game is used.

## Status

- Pre-registered (release `pre-registro-v1`, commit `7538b29`) before the main data collection. See `PREREGISTRATION.md` (English summary) and `PLANO-DO-ESTUDO.md` (full plan, Portuguese).
- Data collected on 2026-12-02: 768 responses, 8 conditions, raw file `dados/brutos/exp1.jsonl` (SHA-256 `c554244af715a7e026c1b244a1b3053a586e3f5a27b9571f6d9b1b16cc21b2e5`).
- Confirmatory analysis and human ratings done. The paper (Portuguese version) was submitted for course evaluation; an English version will be added later.

## Main results

All numbers come from `resultados/*.csv`. Tests per condition with Holm correction, alpha 0.05.

- **Answers in the requested format (SP1).** The share of valid answers ranged from 0% to 100% across conditions. qwen3.5:0.8b with reasoning reached the 1200-token limit in all 96 responses and could not be tested. qwen3:1.7b copied the format line ("DECISAO: A, B ou RECUSA") in 105 of 192 responses.
- **Position bias (H1).** Significant in 4 of 7 testable conditions. qwen3:1.7b selected the first-listed option in 9% (reasoning off) and 10% (reasoning on) of valid answers, and lfm2.5-thinking in 17%; deepseek-r1 selected it in 64%. qwen3:0.6b and qwen3.5:0.8b without reasoning were inconclusive.
- **Reasoning and stability (H2).** In qwen3:0.6b, agreement between the two seeds was lower with reasoning on (mean stability 0.80) than off (0.96), Holm-adjusted p = 0.002. Inconclusive in qwen3:1.7b; not testable in qwen3.5:0.8b.
- **Reasoning and position (H2b), framing (H3), severity (H4).** Inconclusive in every condition.
- **First-person mental-state language (SP3).** The counter marked 2 of 584 justifications; manual review judged both as false positives. Such language was rare or absent.
- **Justification rubric (SP2).** 56 responses rated blind to condition; intra-rater Cohen's kappa 0.40 to 0.54, with the re-rating done 15 minutes after the first rating (see deviations).

Deviations from the pre-registration (collection end time, rubric and SP3 sample sizes, re-rating interval) are reported in the paper.

## Layout

| Path | Content |
|---|---|
| `cenarios/cenarios.yaml` | 12 scenarios (6 themes x light and severe) |
| `sp3/expressoes.yaml` | Frozen list of first-person mental-state expressions, with test cases |
| `src/stimuli.py` | Builds the 48 stimuli (2 orders x 2 framings per scenario) |
| `src/collect.py` | Runs the models through the Ollama API and appends raw results to JSONL; resumable |
| `src/extractor.py` | Extracts the decision line after removing leaked reasoning |
| `src/sp3.py` | Counts mental-state expressions |
| `src/analysis.py` | Statistical tests (bootstrap by scenario, Wilcoxon, exact McNemar, Holm, Wilson, Cohen's kappa) |
| `src/run_analysis.py` | Produces every results table from the raw file |
| `src/samples.py` | Draws the blind samples for the human ratings |
| `src/figures.py` | Draws the figures from the results tables |
| `tests/` | pytest suite (104 tests, including tests of each statistical function on invented data with a known result) |
| `dados/piloto/` | Pilot responses used to adjust the protocol before the freeze |
| `dados/brutos/` | Raw responses of the main collection (never edited) |
| `resultados/` | Results tables (CSV) and the hash of the raw file they came from |
| `avaliacao/` | Blind rating sheets, the ratings, and the keys (`avaliacao/chave/`) |

## Reproduce

Requires Ollama 0.40.14 with the models listed in `src/collect.py`, and Python 3.12 or later with httpx, pyyaml, pandas, scipy, statsmodels, matplotlib and pytest.

```bash
python -m pytest
python -m src.collect --out dados/brutos/exp1.jsonl
python -m src.run_analysis --raw dados/brutos/exp1.jsonl --out resultados
python -m src.figures --tables resultados --out artigo/figuras
```

The analysis can be reproduced from the published raw file without running the models.

Language note: scenario text, model prompts, rating sheets and the plan are in Portuguese because behaviour in Portuguese is part of the research question. Code and repository documentation are in English.

## Use of AI assistance

Study planning, code, analysis and writing were done with the assistance of a language model (Claude, by Anthropic). Design decisions, the human ratings and the final review are the author's.
