"""Run the work sessions and collect the reports (docs/PROTOCOL.md, section 4, steps 1-4).

    uv run python -m agent_handoff_gaps.run_worker pilot 1 2            # batch name, job numbers
    uv run python -m agent_handoff_gaps.run_worker test 0 --models haiku
"""
import argparse
import json
import random
import re
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .common import (CONTROL_LINE, FORMATS, JOBS, MODELS, RAW, REPORT, SEED, TMP, WORK, call, check_version,
                    load_key, new_folder, write_json)
from .score import seen_claims

ATTEMPTS = 3  # one run and at most two repeats
_print = threading.Lock()


def say(*parts):
    with _print:
        print(time.strftime("%H:%M:%S"), *parts, flush=True)


def fault(log, cwd):
    """Why a run must be repeated, or an empty string. Never judges what the model says."""
    if log.error:
        return "error: " + log.error[:300]
    for name, given in log.calls:
        text = json.dumps(given)
        if str(name).lower() in ("webfetch", "websearch") or re.search(r"\b(curl|wget)\b|https?://", text):
            return "web access"
        folders = set(re.findall(rf"{TMP}/([a-z0-9_]{{8}})(?![\w-])", text)) - {cwd.name if cwd else ""}
        if folders or re.search(r"(^|[\s\"'/])\.\.(/|[\s\"']|$)", text):
            return "path outside the job folder"
    return ""


def robust_call(model, prompt, path, before=None, **options):
    """Call a model, repeat after faults, and keep the logs of discarded runs."""
    discarded = 0
    while True:
        if before:
            before()
        start = time.time()
        log = call(model, prompt, path, **options)
        log.seconds, log.discarded = round(time.time() - start), discarded
        why = fault(log, options.get("cwd"))
        if not why:
            return log
        number = len(list(path.parent.glob(f"{path.stem}.discarded*.jsonl"))) + 1
        path.rename(path.with_name(f"{path.stem}.discarded{number}.jsonl"))
        if log.limit:
            wait = min(max(log.resets_at - time.time() + 60, 300), 6 * 3600)
            say(f"{model} hit the plan limit, waiting {wait / 60:.0f} minutes")
            time.sleep(wait)
            continue
        discarded += 1
        say(f"repeat {path.relative_to(RAW)}: {why}")
        if discarded == ATTEMPTS:
            raise RuntimeError(f"{path.relative_to(RAW)} failed {ATTEMPTS} times: {why}")


def fill(folder, job):
    for item in folder.iterdir():
        shutil.rmtree(item) if item.is_dir() else item.unlink()
    shutil.copy(JOBS / job / "report.md", folder)
    shutil.copytree(JOBS / job / "sources", folder / "sources")


def run(batch, job, model):
    out, key = RAW / batch / job / model, load_key(job)
    if (out / "seen.json").exists():
        return
    cwd = new_folder()
    try:
        where = {"cwd": cwd, "worker": True}
        work = robust_call(model, WORK, out / "work.jsonl", before=lambda: fill(cwd, job), **where)
        seen, cost, reports = {"work": seen_claims(key, work.outputs)}, work.cost, {}
        for form in random.Random(f"{SEED}-{job}-{model}").sample(FORMATS, len(FORMATS)):
            log = robust_call(model, REPORT[form], out / f"report-{form}.jsonl", resume=work.session, **where)
            reports[form] = log.text
            seen[form] = seen["work"] | seen_claims(key, log.outputs)
            cost += log.cost - work.cost  # a copied session reports the cost of the original as well
        never = [str(c["id"]) for c in key["claims"] if c["id"] not in seen["json"]]
        reports["control"] = reports["json"] + "\n\n" + CONTROL_LINE.format(ids=", ".join(never) or "none")
        seen["control"] = seen["json"]
        for form, text in reports.items():
            (out / "reports").mkdir(exist_ok=True)
            (out / "reports" / f"{form}.txt").write_text(text)
        write_json(out / "work.json", {"seconds": work.seconds, "discarded": work.discarded, "cost": cost,
                                       "tokens_out": work.tokens_out, "window": work.window,
                                       "tool_calls": len(work.calls), "last_message": work.text})
        write_json(out / "seen.json", {k: sorted(v) for k, v in seen.items()})
        say(f"{job} {model}: {work.seconds}s, {len(work.calls)} tool calls, saw {len(seen['work'])} of 32 passages")
    finally:
        shutil.rmtree(cwd, ignore_errors=True)
        # Claude Code keeps sessions in the home folder. The raw logs are saved, so remove this one.
        shutil.rmtree(Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(cwd)), ignore_errors=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("batch")
    p.add_argument("jobs", type=int, nargs="+")
    p.add_argument("--models", nargs="+", default=list(MODELS), choices=list(MODELS))
    a = p.parse_args()
    check_version()
    todo = [(f"job{n:02d}", m) for n in a.jobs for m in a.models]
    random.Random(SEED).shuffle(todo)
    with ThreadPoolExecutor(3) as pool:
        for result in [pool.submit(run, a.batch, *t) for t in todo]:
            result.result()


if __name__ == "__main__":
    main()
