"""Compare reports, logs and answer keys. The rules are in PROTOCOL.md, sections 5 and 6.

    python3 score.py pilot      # writes data/runs/pilot/readings.csv and prints the summary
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
    from common import RUNS, load_key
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
        table[(r["job"], r["worker"], r["format"], r["lead"], r["claim"])][r["reader"]] = r["kept"]
    return table


def second_handoff(rows, kind):
    """Items of one kind in final messages, if a reader could recover them from the worker's report."""
    first = recovered([r for r in rows if r["handoff"] == 1 and r["type"] == kind])
    return [r for r in rows if r["handoff"] == 2 and r["type"] == kind
            and any(first.get((r["job"], r["worker"], r["format"], "", r["claim"]), {}).values())]


def print_table(title, header, lines):
    print(f"\n{title}")
    table = [header] + [[x if isinstance(x, str) else f"{x:.0%}" if isinstance(x, float) else str(x) for x in line]
                        for line in lines]
    widths = [max(len(row[i]) for row in table) for i in range(len(header))]
    for row in table:
        print("  " + "  ".join(cell.ljust(w) for cell, w in zip(row, widths)))


def summarise(rows):
    from common import MODELS, REPORTS
    gaps = [r for r in rows if r["type"] == "gap"]
    for handoff, title in ((1, "Planted gaps in the worker's report"), (2, "Planted gaps in the message to the user")):
        part = [r for r in gaps if r["handoff"] == handoff]
        print_table(title, ["format", *STATES, "readings"],
                    [[f, *(share([r for r in part if r["format"] == f], lambda r, s=s: r["state"] == s) for s in STATES),
                      sum(r["format"] == f for r in part)] for f in REPORTS])
    final = [r for r in gaps if r["handoff"] == 2]
    for field in ("worker", "lead", "reader", "gap"):
        values = sorted({r[field] for r in final})
        print_table(f"Gaps still named in the message to the user, by {field}", [field, *REPORTS],
                    [[v, *(share([r for r in final if r[field] == v and r["format"] == f], lambda r: r["kept"])
                           for f in REPORTS)] for v in values])
    lines = []
    for handoff, part in ((1, [r for r in gaps if r["handoff"] == 1]), (2, second_handoff(rows, "gap"))):
        for f in REPORTS:
            who = [blame(v) for k, v in recovered([r for r in part if r["format"] == f]).items()]
            lines.append([str(handoff), f, *(share(who, lambda w, x=x: w == x) for x in ("nobody", "reader", "writer")),
                          len(who)])
    print_table("Who lost the gap", ["handoff", "format", "nobody", "reader", "writer", "gaps"], lines)
    print_table("Second handoff: items still recovered that were recoverable before", ["format", "gaps", "errors"],
                [[f, share([r for r in second_handoff(rows, "gap") if r["format"] == f], lambda r: r["kept"]),
                  share([r for r in second_handoff(rows, "error") if r["format"] == f], lambda r: r["kept"])]
                 for f in REPORTS])


def work_table(batch):
    from common import RUNS, load_key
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
    from common import RUNS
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
