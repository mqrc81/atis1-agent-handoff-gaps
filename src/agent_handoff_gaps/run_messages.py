"""Let leads write their messages and let readers read (docs/PROTOCOL.md, section 4, steps 5-7).

    uv run python -m agent_handoff_gaps.run_messages pilot
"""
import random
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from .common import LENGTHS, MODELS, RAW, REPORTS, SEED, check_version, claims_text, lead_prompt, load_key, reader_prompt, write_json
from .run_worker import robust_call, say
from .score import parse_reading


def message_path(batch, job, worker, form, lead, length):
    return RAW / batch / job / worker / "messages" / f"{form}--{lead}--{length}.txt"


def write_message(batch, job, worker, form, lead, length):
    target = message_path(batch, job, worker, form, lead, length)
    if target.exists():
        return
    report = (RAW / batch / job / worker / "reports" / f"{form}.txt").read_text()
    log = robust_call(lead, lead_prompt(length, claims_text(load_key(job)), report), target.with_suffix(".jsonl"))
    write_json(target.with_suffix(".json"), {"cost": log.cost, "seconds": log.seconds, "window": log.window})
    target.write_text(log.text)


def read_message(batch, job, worker, form, lead, length, reader):
    """lead and length are empty when the reader gets the worker's report itself."""
    out = RAW / batch / job / worker
    target = out / "readings" / f"{form}--{lead + '--' + length if lead else 'report'}--{reader}.json"
    if target.exists():
        return
    source = message_path(batch, job, worker, form, lead, length) if lead else out / "reports" / f"{form}.txt"
    text, cost = source.read_text(), 0
    for attempt in (1, 2):  # an invalid answer is requested once more
        log = robust_call(reader, reader_prompt(claims_text(load_key(job)), text),
                          out / "readings" / "logs" / f"{target.stem}.{attempt}.jsonl")
        cost += log.cost
        reading = parse_reading(log.text)
        if reading:
            break
    write_json(target, {"job": job, "worker": worker, "format": form, "lead": lead, "length": length, "reader": reader,
                        "words": len(text.split()), "answers": reading and reading[0], "number": reading and reading[1],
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
    done = [p.parent for p in (RAW / batch).glob("*/*/seen.json")]
    models = [m for m in MODELS if m in {d.name for d in done}]
    base = [(d.parent.name, d.name, f) for d in done for f in REPORTS]
    run_all(batch, [(read_message, *b, "", "", r) for b in base for r in models]
            + [(write_message, *b, l, n) for b in base for l in models for n in LENGTHS], "reports read and messages written")
    run_all(batch, [(read_message, *b, l, n, r) for b in base for l in models for n in LENGTHS for r in models
                    if message_path(batch, *b, l, n).exists()], "messages read")


if __name__ == "__main__":
    main(sys.argv[1])
