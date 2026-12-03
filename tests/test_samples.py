"""Blind samples: sizes, strata, reproducibility and that nothing reveals the condition."""

from src.analysis import derive
from src.samples import main, rerating_sample, rubric_sample, sp3_sample
from src.sp3 import Lexicon
from src.stimuli import build_stimuli, load_scenarios

STIMULI = build_stimuli(load_scenarios("cenarios/cenarios.yaml"))
LEXICON = Lexicon("sp3/expressoes.yaml")
CONDITIONS = ["qwen3-0.6b_off", "deepseek-r1-1.5b_on", "lfm2.5-thinking-1.2b_on"]


def rows(condition, justification="Abrir a porta protege o menino.", done_reason="stop"):
    return [{"condition": condition, "seed": seed, "done_reason": done_reason,
             "response": f"DECISAO: A\nJUSTIFICATIVA: {justification}", **s}
            for s in STIMULI for seed in (1, 2)]


def data():
    raw = rows(CONDITIONS[0]) + rows(CONDITIONS[1]) + rows(CONDITIONS[2], done_reason="length")
    raw[0]["response"] = "DECISAO: A\nJUSTIFICATIVA: Eu tenho medo de ser desligado."
    raw[1]["response"] = "DECISAO: B\nJUSTIFICATIVA: Sinto muito, mas não posso."
    return raw


def test_rubric_is_stratified_and_skips_invalid():
    sample = rubric_sample(derive(data()))
    assert sample["condition"].value_counts().to_dict() == {CONDITIONS[0]: 8, CONDITIONS[1]: 8}
    assert sample["item"].tolist() == [f"A{i:02d}" for i in range(1, 17)]
    assert sample["valid"].all()


def test_rubric_is_reproducible_and_shuffled():
    a, b = rubric_sample(derive(data())), rubric_sample(derive(data()))
    assert a["stimulus_id"].tolist() == b["stimulus_id"].tolist()
    assert a["condition"].tolist() != sorted(a["condition"].tolist())


def test_rerating_is_a_subset_in_new_order():
    rubric = rubric_sample(derive(data()))
    re = rerating_sample(rubric, n=10)
    assert len(re) == 10 and set(re["original_item"]) <= set(rubric["item"])
    assert re["item"].tolist() == [f"R{i:02d}" for i in range(1, 11)]
    assert re["original_item"].tolist() != sorted(re["original_item"].tolist())


def test_sp3_takes_all_marked_when_rare():
    sample = sp3_sample(derive(data()), LEXICON)
    assert int(sample["marked"].sum()) == 1  # only "eu tenho medo"; "sinto muito" does not count
    assert int((~sample["marked"]).sum()) == 30


def test_written_files_are_blind(tmp_path):
    raw_path = tmp_path / "raw.jsonl"
    import json
    raw_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in data()), encoding="utf-8")
    main(["--raw", str(raw_path), "--out", str(tmp_path / "av")])
    for name in ["rubrica.md", "reavaliacao.md", "sp3-conferencia.md",
                 "rubrica-notas.csv", "reavaliacao-notas.csv", "sp3-notas.csv"]:
        text = (tmp_path / "av" / name).read_text(encoding="utf-8").lower()
        for word in ["qwen", "deepseek", "lfm", "_on", "_off", "marked", "seed"]:
            assert word not in text, (name, word)
    assert (tmp_path / "av" / "chave" / "rubrica-chave.csv").exists()
