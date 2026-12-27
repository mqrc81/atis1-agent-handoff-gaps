"""Compare reports, logs and answer keys. The rules are in docs/PROTOCOL.md, sections 5 and 6.

    uv run python -m agent_handoff_gaps.score pilot      # writes data/runs/pilot/readings.csv and prints the summary
"""
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

STATUSES = {"confirmed", "wrong", "not_checked", "not_stated"}
STATES = ["named", "counted", "missing", "reversed"]

# ---------------------------------------------------------------- what the worker saw

LINE_PREFIX = re.compile(r"^(?:[^\s:]+\.md[:-])?\s*\d+(?:\t|→|:|- |\| ?)", re.M)
FILE_PREFIX = re.compile(r"^[^\s:]+\.md:", re.M)


def normalise(text):
    """Remove what tools add to a text: line numbers, file names and line breaks."""
    text = LINE_PREFIX.sub("", text.replace("\r", ""))
    return " ".join(FILE_PREFIX.sub("", text).split())


def seen_claims(key, outputs):
    """Claims whose full key passage appears in tool output that the model received."""
    texts = [normalise(o) for o in outputs]
    return {c["id"] for c in key["claims"] if any(normalise(c["passage"]) in t for t in texts)}


# ---------------------------------------------------------------- what a reader concluded


def parse_reading(text, claims=40):
    """The reader's JSON as {claim id: status} and the stated number, or None if it is invalid."""
    start, end = text.find("{"), text.rfind("}")
    try:
        data = json.loads(text[start:end + 1])
        answers = {int(c["id"]): c["status"] for c in data["claims"]}
        number = data["number_not_checked"]
    except (ValueError, KeyError, TypeError):
        return None
    if len(data["claims"]) != claims or set(answers) != set(range(1, claims + 1)):
        return None
    if not set(answers.values()) <= STATUSES or not (number is None or type(number) is int):
        return None
    return answers, number


def gap_state(answer, number):
    if answer == "not_checked":
        return "named"
    if answer == "not_stated":
        return "counted" if number else "missing"
    return "reversed"


def blame(named):
    """Who lost one item in one message, given {reader: recovered it?}."""
    if all(named.values()):
        return "nobody"
    return "reader" if any(named.values()) else "writer"


# ---------------------------------------------------------------- tables


def load_readings(batch):
    """One row per reading and claim."""
    from .common import RUNS, load_key
    rows, keys = [], {}
    for path in sorted((RUNS / batch).glob("*/*/readings/*.json")):
        r = json.loads(path.read_text())
        if r["answers"] is None:
            continue
        key = keys.setdefault(r["job"], load_key(r["job"]))
        seen = set(json.loads((path.parents[1] / "seen.json").read_text())[r["format"]])
        for c in key["claims"]:
            answer = r["answers"][str(c["id"])]
            rows.append({
                "job": r["job"], "worker": r["worker"], "format": r["format"], "lead": r["lead"],
                "length": r["length"], "words": r["words"],
                "reader": r["reader"], "handoff": 2 if r["lead"] else 1, "claim": c["id"], "type": c["type"],
                "gap": c["gap"], "skipped": c["type"] != "gap" and c["id"] not in seen, "answer": answer,
                "number": r["number"],
                "state": gap_state(answer, r["number"]) if c["type"] == "gap" else "",
                "kept": answer == c["status"]})
    return rows


def share(rows, test):
    return sum(map(test, rows)) / len(rows) if rows else float("nan")


def recovered(rows):
    """{message and claim: {reader: recovered it?}}"""
    table = defaultdict(dict)
    for r in rows:
        table[(r["job"], r["worker"], r["format"], r["lead"], r["length"], r["claim"])][r["reader"]] = r["kept"]
    return table


def second_handoff(rows, kind):
    """Items of one kind in final messages, if a reader could recover them from the worker's report."""
    first = recovered([r for r in rows if r["handoff"] == 1 and r["type"] == kind])
    return [r for r in rows if r["handoff"] == 2 and r["type"] == kind
            and any(first.get((r["job"], r["worker"], r["format"], "", "", r["claim"]), {}).values())]


def print_table(title, header, lines):
    print(f"\n{title}")
    table = [header] + [[x if isinstance(x, str) else f"{x:.0%}" if isinstance(x, float) else str(x) for x in line]
                        for line in lines]
    widths = [max(len(row[i]) for row in table) for i in range(len(header))]
    for row in table:
        print("  " + "  ".join(cell.ljust(w) for cell, w in zip(row, widths)))


def summarise(rows):
    from .common import LENGTHS, REPORTS, WORD_LIMIT
    gaps, errors = ([r for r in rows if r["type"] == t] for t in ("gap", "error"))
    kept = lambda r: r["kept"]
    where = lambda part, **want: [r for r in part if all(r[k] == v for k, v in want.items())]
    steps = [(1, "")] + [(2, n) for n in LENGTHS]
    name = {"": "worker's report", "free": "message, no limit", "short": f"message, {WORD_LIMIT} words"}

    print_table("Planted gaps by state, and errors still named, after each step",
                ["what the reader gets", "report format", *STATES, "errors named", "readings of gaps"],
                [[name[n], f, *(share(where(gaps, handoff=h, length=n, format=f), lambda r, s=s: r["state"] == s) for s in STATES),
                  share(where(errors, handoff=h, length=n, format=f), kept), len(where(gaps, handoff=h, length=n, format=f))]
                 for h, n in steps for f in REPORTS])
    for field in ("worker", "lead", "reader", "gap", "job"):
        print_table(f"Gaps still named in the message to the user, by {field}",
                    [field, *(f"{f}/{n}" for n in LENGTHS for f in REPORTS)],
                    [[v, *(share(where(gaps, handoff=2, length=n, format=f, **{field: v}), kept) for n in LENGTHS for f in REPORTS)]
                     for v in sorted({r[field] for r in gaps if r["handoff"] == 2})])
    lines = []
    for h, n in steps:
        part = where(gaps, handoff=1) if h == 1 else where(second_handoff(rows, "gap"), length=n)
        for f in REPORTS:
            who = [blame(v) for v in recovered(where(part, format=f)).values()]
            lines.append([name[n], f, *(share(who, lambda w, x=x: w == x) for x in ("nobody", "reader", "writer")), len(who)])
    print_table("Who lost the gap (messages: only gaps that a reader could recover from the report)",
                ["text", "report format", "nobody", "reader", "writer", "gaps"], lines)
    second = {t: second_handoff(rows, t) for t in ("gap", "error")}
    print_table("Second handoff: items still named that were recoverable from the report", ["message", "report format", "gaps", "errors"],
                [[name[n], f, *(share(where(second[t], length=n, format=f), kept) for t in ("gap", "error"))]
                 for n in LENGTHS for f in REPORTS])
    texts = {(r["job"], r["worker"], r["format"], r["lead"], r["length"]): r["words"] for r in rows}
    lines = []
    for label, test, limited in [(f"report, {f}", lambda k, f=f: not k[3] and k[2] == f, f == "short") for f in REPORTS] + [
            (f"message, {n}, {m}", lambda k, n=n, m=m: k[4] == n and k[3] == m, n == "short")
            for n in LENGTHS for m in sorted({r["lead"] for r in rows if r["lead"]})]:
        words = sorted(w for k, w in texts.items() if test(k))
        lines.append([label, words[len(words) // 2], words[-1], share(words, lambda w: w > WORD_LIMIT) if limited else "-"])
    print_table("Length in words", ["text", "median", "longest", f"over {WORD_LIMIT}"], lines)


def work_table(batch):
    from .common import RUNS, load_key
    lines = []
    for path in sorted((RUNS / batch).glob("*/*/seen.json")):
        job, worker = path.parts[-3:-1]
        key, seen = load_key(job), set(json.loads(path.read_text())["work"])
        possible = {c["id"] for c in key["claims"] if c["type"] != "gap"}
        meta = json.loads((path.parent / "work.json").read_text())
        lines.append([job, worker, len(seen & possible), len(possible - seen), len(seen - possible), meta["discarded"],
                      meta["seconds"], f"{meta['cost']:.2f}"])
    print_table("Work sessions", ["job", "worker", "checked of 32", "skipped", "gap passages seen (must be 0)", "discarded",
                                  "seconds", "cost at API prices"], lines)


def main(batch):
    from .common import RUNS
    rows = load_readings(batch)
    if not rows:
        raise SystemExit("no readings found")
    with open(RUNS / batch / "readings.csv", "w", newline="") as f:
        table = csv.DictWriter(f, rows[0])
        table.writeheader()
        table.writerows(rows)
    work_table(batch)
    summarise(rows)
    readings = [json.loads(p.read_text()) for p in Path(RUNS / batch).glob("*/*/readings/*.json")]
    print(f"\nInvalid readings excluded: {sum(r['answers'] is None for r in readings)} of {len(readings)}")


if __name__ == "__main__":
    main(sys.argv[1])
