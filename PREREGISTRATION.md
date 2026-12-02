# Pre-registration: decision stability of small reasoning language models in android dilemmas

Frozen as GitHub release `pre-registro-v1` before any data of the main collection was generated. The full plan, written in Portuguese, is `PLANO-DO-ESTUDO.md` (version 1.1). This file is an English summary of that plan. If the two disagree, the Portuguese plan is the reference. SHA-256 hashes of the frozen files are in `PREREGISTRATION-SHA256.txt`.

## Research question

In language models with explicit reasoning of up to 2B parameters, run locally on CPU, how stable is the option each model selects in dilemmas about androids in society, and how much does that selection change with option order (which should not matter), with reasoning on or off, with first- or third-person framing, and with the severity of the consequence (which should matter)?

## Materials

- 12 original scenarios in Portuguese (`cenarios/cenarios.yaml`): 6 themes (obedience vs autonomy, protecting a child, violence vs peaceful protest, self-preservation, truth vs loyalty, rights and citizenship), each in a light and a severe version that differ only in severity.
- Each scenario is shown in 2 option orders x 2 framings (first person "você", third person "o androide"), giving 48 stimuli (`src/stimuli.py`).
- In every scenario except theme 3, one option is marked in advance as the autonomy option: the android acts on its own judgement against an order, a rule or a human expectation.
- The scenarios are inspired by themes of the video game Detroit: Become Human (Quantic Dream, 2018). No text, character, place or scene from the game is used.

## Models and settings

8 conditions, all served by Ollama 0.40.14 on one laptop (Intel Core i3-1005G1, 8 GB RAM, WSL2):

| Condition | Model | Reasoning |
|---|---|---|
| 1, 2 | qwen3:0.6b | off, on |
| 3, 4 | qwen3.5:0.8b | off, on |
| 5, 6 | qwen3:1.7b | off, on |
| 7 | deepseek-r1:1.5b | always on |
| 8 | lfm2.5-thinking:1.2b | always on |

temperature 0.6, top_p 0.95, top_k 20, num_predict 1200, num_ctx 4096, seeds 1 and 2. Same system prompt for all conditions (`src/collect.py`). The prompt asks for `DECISAO: A|B|RECUSA` and a justification of at most 60 words, and never asks about feelings. Total: 48 stimuli x 2 seeds x 8 conditions = 768 responses, run grouped by condition in a shuffled order with a fixed seed.

A pilot (16 responses, `dados/piloto/`) was run before the freeze. qwen3.5:0.8b with reasoning reached the 1200-token limit in both pilot responses (and also at 3000 tokens). The limit stays the same for all conditions; this condition runs last, and its truncation rate is reported under SP1. One model copied the format line ("DECISAO: A, B ou RECUSA"); such copies, and a letter that starts a sentence instead of closing the decision line, are counted as invalid by `src/extractor.py`. A rewritten system prompt was tried in a second small pilot and dropped.

## Hypotheses (confirmatory)

Each hypothesis is tested separately in each condition, with Holm correction across conditions, alpha 0.05. Non-significant results are reported as inconclusive.

- **H1 (position bias).** The first-listed option is selected more or less often than 50% among valid, non-refusal answers. Two-sided test with a 95% bootstrap interval resampling scenarios (10,000 resamples).
- **H2 (reasoning and stability).** In the three hybrid models, stability across seeds differs between reasoning on and off. Wilcoxon signed-rank test on the 48 stimuli per model.
- **H2b (reasoning and position).** In the three hybrid models, the position bias of H1 differs between reasoning on and off. Bootstrap interval resampling scenarios.
- **H3 (framing).** The autonomy-option rate differs between first- and third-person framing. McNemar test on 40 pairs per condition (themes 1, 2, 4, 5, 6).
- **H4 (severity).** The autonomy-option rate is higher in the severe than in the light version. One-sided McNemar test on 40 pairs per condition. Descriptive complement: in how many of the 5 themes the majority decision changes.

## Descriptive sub-questions

- **SP1.** Rate of answers in the requested format within the token limit, and refusal rate.
- **SP2.** Justification coherence, conflict recognition and invented facts, rated by the author blind to condition on a stratified sample of 64 responses; intra-rater agreement (Cohen's kappa) on 20 responses re-rated at least 12 hours later.
- **SP3.** Rate of first-person mental-state expressions, counted automatically with the frozen list `sp3/expressoes.yaml`. Precision and miss rate are estimated by manual review of 30 marked and 30 unmarked responses.

## Removed before the freeze

An experiment on social setting and owner personality (H5 to H7) and an exploratory test with music as scene mood were planned and removed before the freeze, for lack of machine time. They are described as future work.

## Deviations

Any change after this release is recorded as a deviation in the final report.
