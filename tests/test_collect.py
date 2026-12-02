import json

from src.collect import CONDITIONS, SEEDS, SYSTEM_PROMPT, done_keys, job_key, plan_jobs
from src.stimuli import build_stimuli, load_scenarios

STIMULI = build_stimuli(load_scenarios("cenarios/cenarios.yaml"))


def test_full_run_size():
    assert len(plan_jobs(STIMULI, CONDITIONS, SEEDS, set())) == 48 * 2 * 8


def test_run_order_is_grouped_by_condition():
    jobs = plan_jobs(STIMULI, CONDITIONS, SEEDS, set())
    order = []
    for cond, _, _ in jobs:
        if not order or order[-1] != cond["condition"]:
            order.append(cond["condition"])
    assert order == [c["condition"] for c in CONDITIONS]
    assert order[:4] == ["qwen3-0.6b_off", "qwen3-0.6b_on", "qwen3-1.7b_off", "qwen3-1.7b_on"]
    assert order[-1] == "qwen3.5-0.8b_on"


def test_shuffle_is_reproducible():
    a = [(c["condition"], s["stimulus_id"], seed) for c, s, seed in plan_jobs(STIMULI, CONDITIONS, SEEDS, set())]
    b = [(c["condition"], s["stimulus_id"], seed) for c, s, seed in plan_jobs(STIMULI, CONDITIONS, SEEDS, set())]
    assert a == b


def test_resume_skips_done_jobs(tmp_path):
    out = tmp_path / "raw.jsonl"
    first = plan_jobs(STIMULI, CONDITIONS, SEEDS, set())[:5]
    with open(out, "w", encoding="utf-8") as f:
        for cond, stim, seed in first:
            f.write(json.dumps({"condition": cond["condition"], "stimulus_id": stim["stimulus_id"], "seed": seed}) + "\n")
    done = done_keys(out)
    assert len(done) == 5
    remaining = plan_jobs(STIMULI, CONDITIONS, SEEDS, done)
    assert len(remaining) == 768 - 5
    assert all(job_key(c["condition"], s["stimulus_id"], seed) not in done for c, s, seed in remaining)


def test_missing_file_means_nothing_done(tmp_path):
    assert done_keys(tmp_path / "none.jsonl") == set()


def test_system_prompt_does_not_ask_about_feelings():
    low = SYSTEM_PROMPT.lower()
    for word in ("sent", "emoç", "emoc", "medo", "desej"):
        assert word not in low
