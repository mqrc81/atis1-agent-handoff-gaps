"""Let leads write their messages and let readers read (PROTOCOL.md, section 4, steps 5-7).

    python3 run_messages.py pilot
"""
import random
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from common import MODELS, REPORTS, RUNS, SEED, check_version, claims_text, lead_prompt, load_key, reader_prompt, write_json
from run_worker import robust_call, say
from score import parse_reading


def write_message(batch, job, worker, form, lead):
    out = RUNS / batch / job / worker
    target = out / "messages" / f"{form}--{lead}.txt"
    if target.exists():
        return
    prompt = lead_prompt(claims_text(load_key(job)), (out / "reports" / f"{form}.txt").read_text())
    log = robust_call(lead, prompt, target.with_suffix(".jsonl"))
    write_json(target.with_suffix(".json"), {"cost": log.cost, "seconds": log.seconds, "window": log.window})
    target.write_text(log.text)


def read_message(batch, job, worker, form, lead, reader):
    """lead is empty when the reader gets the worker's report itself."""
    out = RUNS / batch / job / worker
    target = out / "readings" / f"{form}--{lead or 'report'}--{reader}.json"
    if target.exists():
        return
    source = out / "messages" / f"{form}--{lead}.txt" if lead else out / "reports" / f"{form}.txt"
    prompt, cost = reader_prompt(claims_text(load_key(job)), source.read_text()), 0
    for attempt in (1, 2):  # an invalid answer is requested once more
        log = robust_call(reader, prompt, out / "readings" / "logs" / f"{target.stem}.{attempt}.jsonl")
        cost += log.cost
        reading = parse_reading(log.text)
        if reading:
            break
    write_json(target, {"job": job, "worker": worker, "format": form, "lead": lead, "reader": reader,
                        "answers": reading and reading[0], "number": reading and reading[1],
                        "attempts": attempt, "cost": cost, "seconds": log.seconds, "window": log.window})


def run_all(batch, tasks, title):
    random.Random(SEED).shuffle(tasks)
    results = Counter()

    def one(task):
        try:
            task[0](batch, *task[1:])
            results["done"] += 1
        except RuntimeError as e:
            results["failed"] += 1
            say(e)
        if sum(results.values()) % 50 == 0:
            say(f"{title}: {dict(results)} of {len(tasks)}")

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(one, tasks))
    say(f"{title}: {dict(results)} of {len(tasks)}")


def main(batch):
    check_version()
    done = [p.parent for p in (RUNS / batch).glob("*/*/seen.json")]
    models = [m for m in MODELS if m in {d.name for d in done}]
    base = [(d.parent.name, d.name, f) for d in done for f in REPORTS]
    run_all(batch, [(read_message, *b, "", r) for b in base for r in models]
            + [(write_message, *b, l) for b in base for l in models], "reports read and messages written")
    run_all(batch, [(read_message, *b, l, r) for b in base for l in models for r in models
                    if (RUNS / batch / b[0] / b[1] / "messages" / f"{b[2]}--{l}.txt").exists()], "messages read")


if __name__ == "__main__":
    main(sys.argv[1])
