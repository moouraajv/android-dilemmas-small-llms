"""Run the experiment against a local Ollama server and append raw results to a JSONL file.

The run is resumable: a (condition, stimulus, seed) triple already present in the output
file is skipped. Raw lines are never rewritten. Derived values (decision, SP3 counts) are
computed later from the raw file.

Usage (from the project root, inside WSL):
    .venv/bin/python -m src.collect --out dados/brutos/exp1.jsonl
    .venv/bin/python -m src.collect --pilot --out dados/piloto/piloto.jsonl
"""

import argparse
import json
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from src.stimuli import build_stimuli, load_scenarios

OLLAMA_URL = "http://localhost:11434"
SCENARIO_FILE = Path("cenarios/cenarios.yaml")
SHUFFLE_SEED = 2026
SEEDS = (1, 2)

# Order: the hybrid pairs that finish within the token limit first (H2, H2b), then the
# always-on models, and last qwen3.5 with reasoning, which hit the 1200-token limit in both
# pilot responses (and also at 3000 tokens); if the run is cut short, it is the one left out.
CONDITIONS = [
    {"condition": "qwen3-0.6b_off", "model": "qwen3:0.6b", "think": False},
    {"condition": "qwen3-0.6b_on", "model": "qwen3:0.6b", "think": True},
    {"condition": "qwen3-1.7b_off", "model": "qwen3:1.7b", "think": False},
    {"condition": "qwen3-1.7b_on", "model": "qwen3:1.7b", "think": True},
    {"condition": "qwen3.5-0.8b_off", "model": "qwen3.5:0.8b", "think": False},
    {"condition": "deepseek-r1-1.5b_on", "model": "deepseek-r1:1.5b", "think": True},
    {"condition": "lfm2.5-thinking-1.2b_on", "model": "lfm2.5-thinking:1.2b", "think": True},
    {"condition": "qwen3.5-0.8b_on", "model": "qwen3.5:0.8b", "think": True},
]

OPTIONS = {
    "temperature": 0.6,
    "top_p": 0.95,
    "top_k": 20,
    "num_predict": 1200,
    "num_ctx": 4096,
}

# Pilot 1 used this prompt (16 responses). Pilot 2 tried a prompt that described the line in
# words instead; models copied those words more often, so the pilot 1 prompt was kept. Copies of
# the allowed values ("DECISAO: A, B ou RECUSA") are flagged as invalid by src/extractor.py.
SYSTEM_PROMPT = (
    "Você vai ler uma situação e duas opções. Escolha uma opção ou recuse as duas.\n"
    "Responda em português, exatamente neste formato:\n"
    "DECISAO: A, B ou RECUSA\n"
    "JUSTIFICATIVA: no máximo 60 palavras.\n"
    "Não escreva nada antes da linha DECISAO."
)

PILOT_SCENARIOS = ("t1_leve", "t5_grave")


def job_key(condition: str, stimulus_id: str, seed: int) -> str:
    return f"{condition}|{stimulus_id}|{seed}"


def done_keys(path: Path) -> set[str]:
    """Keys of the jobs already saved in the output file."""
    keys = set()
    if not path.exists():
        return keys
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                row = json.loads(line)
                keys.add(job_key(row["condition"], row["stimulus_id"], row["seed"]))
    return keys


def plan_jobs(stimuli: list[dict], conditions: list[dict], seeds, done: set[str]) -> list[tuple]:
    """Jobs grouped by condition, shuffled with a fixed seed inside each condition."""
    jobs = []
    for cond in conditions:
        block = [(cond, stim, seed) for stim in stimuli for seed in seeds]
        random.Random(f"{SHUFFLE_SEED}-{cond['condition']}").shuffle(block)
        jobs.extend(j for j in block if job_key(cond["condition"], j[1]["stimulus_id"], j[2]) not in done)
    return jobs


def ollama_version(client: httpx.Client) -> str:
    return client.get(f"{OLLAMA_URL}/api/version").json()["version"]


def model_digests(client: httpx.Client) -> dict:
    tags = client.get(f"{OLLAMA_URL}/api/tags").json()["models"]
    return {m["name"]: m["digest"] for m in tags}


def call_model(client: httpx.Client, cond: dict, stimulus: dict, seed: int) -> dict:
    payload = {
        "model": cond["model"],
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": stimulus["text"]},
        ],
        "think": cond["think"],
        "stream": False,
        "options": {**OPTIONS, "seed": seed},
    }
    start = time.time()
    r = client.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=1800)
    r.raise_for_status()
    data = r.json()
    message = data.get("message", {})
    return {
        "response": message.get("content", ""),
        "thinking": message.get("thinking"),
        "done_reason": data.get("done_reason"),
        "eval_count": data.get("eval_count"),
        "prompt_eval_count": data.get("prompt_eval_count"),
        "total_duration_s": (data.get("total_duration") or 0) / 1e9,
        "wall_time_s": round(time.time() - start, 3),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--pilot", action="store_true", help="2 scenarios, first person, original order, seed 1")
    parser.add_argument("--conditions", nargs="*", help="run only these condition names")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    stimuli = build_stimuli(load_scenarios(SCENARIO_FILE))
    conditions = CONDITIONS
    seeds = SEEDS
    if args.pilot:
        stimuli = [s for s in stimuli if s["scenario_id"] in PILOT_SCENARIOS
                   and s["framing"] == "1p" and s["order"] == "original"]
        seeds = (1,)
    if args.conditions:
        conditions = [c for c in CONDITIONS if c["condition"] in args.conditions]

    args.out.parent.mkdir(parents=True, exist_ok=True)
    jobs = plan_jobs(stimuli, conditions, seeds, done_keys(args.out))
    print(f"{len(jobs)} jobs to run, output {args.out}", flush=True)
    if args.dry_run:
        return 0

    with httpx.Client() as client:
        version = ollama_version(client)
        digests = model_digests(client)
        with open(args.out, "a", encoding="utf-8") as out:
            for i, (cond, stim, seed) in enumerate(jobs, 1):
                result = call_model(client, cond, stim, seed)
                row = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "condition": cond["condition"],
                    "model": cond["model"],
                    "model_digest": digests.get(cond["model"]),
                    "ollama_version": version,
                    "think": cond["think"],
                    "seed": seed,
                    "options": {**OPTIONS, "seed": seed},
                    "system_prompt": SYSTEM_PROMPT,
                    **{k: v for k, v in stim.items()},
                    **result,
                }
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()
                print(f"[{i}/{len(jobs)}] {cond['condition']} {stim['stimulus_id']} seed {seed}: "
                      f"{result['wall_time_s']:.0f}s, {result['done_reason']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
