# Decision stability of small reasoning language models in android dilemmas

Study of how small local language models with explicit reasoning (0.6B to 1.7B parameters, run on a laptop CPU with Ollama) choose between two options in dilemmas about androids in society, and how that choice changes with option order, reasoning on or off, first- or third-person framing, and the severity of the consequence.

Course project for the Artificial Intelligence course (Analysis and Systems Development), 2026. The scenarios are original texts in Portuguese, inspired by themes of the video game Detroit: Become Human (Quantic Dream, 2018); no text, character, place or scene from the game is used.

## Status

Pre-registered (release `pre-registro-v1`) before the main data collection. See `PREREGISTRATION.md` (English summary) and `PLANO-DO-ESTUDO.md` (full plan, Portuguese).

## Layout

| Path | Content |
|---|---|
| `cenarios/cenarios.yaml` | 12 scenarios (6 themes x light and severe) |
| `sp3/expressoes.yaml` | Frozen list of first-person mental-state expressions, with test cases |
| `src/stimuli.py` | Builds the 48 stimuli (2 orders x 2 framings per scenario) |
| `src/collect.py` | Runs the models through the Ollama API and appends raw results to JSONL; resumable |
| `src/extractor.py` | Extracts the decision line after removing leaked reasoning |
| `src/sp3.py` | Counts mental-state expressions |
| `tests/` | pytest suite |
| `dados/piloto/` | Pilot responses used to adjust the protocol before the freeze |

## Reproduce

Requires Ollama 0.40.14 with the models listed in `src/collect.py`, and Python 3.12 or later with httpx, pyyaml and pytest.

```bash
python -m pytest
python -m src.collect --out dados/brutos/exp1.jsonl
```

Language note: scenario text, model prompts and the plan are in Portuguese because behaviour in Portuguese is part of the research question. Code, documentation of the repository and the final paper are in English.
