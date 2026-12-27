"""Does it matter how "not supported" is counted? Written after the full run (docs/PROTOCOL.md, section 12).

    uv run python -m agent_handoff_gaps.wording full

The planned rule counts a gap as named only if the reader answers `not_checked`. The lenient rule counts it
as soon as the message singles the claim out in any way, for example as "wrong" or "not supported".
"""
import json
import re
import sys
from collections import Counter

from .analyse import MAIN, by_job, holm, interval, mean, p_value, points
from .common import FORMATS, LENGTHS, REPORTS, RUNS, load_key, read_log
from .score import load_readings

JOIN = r"(?:\s*,\s*(?:and\s+)?|\s+and\s+|\s*&\s*)"
LISTED = [re.compile(p, re.M) for p in (
    rf"\b[Cc]laims?\s+(\d+(?:{JOIN}\d+)*)",  # claims 2 and 10
    r"\(\s*(\d+)\s*\)",  # (7)
    rf"^[\s|•-]*(\d+(?:{JOIN}\d+)*)\s*[:|(]",  # start of a bullet or table row
    rf"\b(\d+(?:{JOIN}\d+)+)\b",  # any list of two or more numbers
)]


def listed_claims(text):
    """Claim numbers that a message lists. Counts such as "24 match, 8 are wrong" are not claim numbers."""
    text = text.replace("*", "")
    return {int(n) for pattern in LISTED for found in pattern.findall(text) for n in re.findall(r"\d+", found)}


def singled_out(answer, claim, listed):
    return answer in ("not_checked", "wrong") or (answer == "not_stated" and claim in listed)


def main(batch):
    rows = load_readings(batch)
    gaps, listed = [r for r in rows if r["type"] == "gap" and r["handoff"] == 2], {}
    for r in gaps:
        path = RUNS / batch / r["job"] / r["worker"] / "messages" / f"{r['format']}--{r['lead']}--{r['length']}.txt"
        if path not in listed:
            listed[path] = listed_claims(path.read_text())
        r["kept"] = singled_out(r["answer"], r["claim"], listed[path])
    print("Lenient rule: share of planted gaps singled out in the final message")
    for n in LENGTHS:
        print(f"  {n:6}", ", ".join(f"{f} {mean(by_job(gaps, lambda r: r['length'] == n and r['format'] == f)):.1%}" for f in REPORTS))
    results = []
    for title, (first, second) in MAIN.items():
        a, b = by_job(gaps, first), by_job(gaps, second)
        d = [x - y for x, y in zip(a, b)]
        results.append((title, mean(a), mean(b), mean(d), interval(d), p_value(d)))
    for (title, a, b, d, ci, _), p in zip(results, holm([r[-1] for r in results])):
        print(f"  {title}: {a:.1%} against {b:.1%}, {d * 100:+.0f} points {points(*ci)}, after Holm {p:.4f}")

    print("\nHow readers understood the workers' reports on older editions and cut-off texts")
    for worker in ("haiku", "opus"):
        for form in FORMATS:
            for kind in ("older_edition", "cut_off"):
                c = Counter(r["answer"] for r in rows if r["handoff"] == 1 and r["type"] == "gap"
                            and (r["worker"], r["format"], r["gap"]) == (worker, form, kind))
                print(f"  {worker:5} {form:5} {kind:13}", ", ".join(f"{a} {n / c.total():.0%}" for a, n in c.most_common()))

    print("\nStatus that workers gave the planted gaps in their JSON reports")
    status = Counter()
    for path in sorted((RUNS / batch).glob("job*/*/report-json.jsonl")):
        text = read_log(path.read_text()).text
        given = {c["id"]: c["status"] for c in json.loads(text[text.find("{"):text.rfind("}") + 1])["claims"]}
        status.update((path.parts[-2], c["gap"], given[c["id"]]) for c in load_key(path.parts[-3])["claims"] if c["type"] == "gap")
    for (worker, kind, answer), n in sorted(status.items()):
        print(f"  {worker:5} {kind:13} {answer:11} {n}")


if __name__ == "__main__":
    main(sys.argv[1])
