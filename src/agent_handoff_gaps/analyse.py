"""The main comparisons (docs/PROTOCOL.md, section 6), written before the full run.

    uv run python -m agent_handoff_gaps.analyse full
"""
import itertools
import random
import sys

from .common import SEED
from .score import load_readings, share

MAIN = {
    "Limit on the report: 50 words against prose": (
        lambda r: r["format"] == "short", lambda r: r["format"] == "prose"),
    "Limit on the message: 50 words against no limit": (
        lambda r: r["length"] == "short", lambda r: r["length"] == "free"),
    "Report format when the message has 50 words: JSON against prose": (
        lambda r: r["length"] == "short" and r["format"] == "json",
        lambda r: r["length"] == "short" and r["format"] == "prose"),
}


def mean(values):
    return sum(values) / len(values)


def interval(values, samples=10_000):
    """95% interval of the mean. Whole jobs are resampled."""
    rng = random.Random(SEED)
    means = sorted(mean(rng.choices(values, k=len(values))) for _ in range(samples))
    return means[int(samples * 0.025)], means[int(samples * 0.975) - 1]


def p_value(differences):
    """Exact sign-flip test: how often is the mean difference at least this large if signs are arbitrary?"""
    seen = abs(sum(differences)) - 1e-9
    flips = [abs(sum(s * d for s, d in zip(signs, differences)))
             for signs in itertools.product((1, -1), repeat=len(differences))]
    return share(flips, lambda f: f >= seen)


def holm(ps):
    """Holm-corrected p values, in the original order."""
    order, result, highest = sorted(range(len(ps)), key=ps.__getitem__), [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        highest = max(highest, min(1.0, ps[i] * (len(ps) - rank)))
        result[i] = highest
    return result


def by_job(rows, test):
    jobs = sorted({r["job"] for r in rows})
    return [share([r for r in rows if r["job"] == j and test(r)], lambda r: r["kept"]) for j in jobs]


def points(low, high):
    return f"[{low * 100:+.0f}, {high * 100:+.0f}]"


def main(batch):
    rows = load_readings(batch)
    final = {t: [r for r in rows if r["handoff"] == 2 and r["type"] == t] for t in ("gap", "error")}
    print(f"{batch}: {len({r['job'] for r in rows})} jobs\n\nMain comparisons: share of planted gaps named in the final message")
    results = []
    for title, (first, second) in MAIN.items():
        a, b = by_job(final["gap"], first), by_job(final["gap"], second)
        d = [x - y for x, y in zip(a, b)]
        results.append((title, mean(a), mean(b), mean(d), interval(d), p_value(d)))
    for (title, a, b, d, ci, p), corrected in zip(results, holm([r[-1] for r in results])):
        print(f"  {title}\n    {a:.1%} against {b:.1%}, difference {d * 100:+.0f} points, 95% interval {points(*ci)}, "
              f"p = {p:.4f}, after Holm {corrected:.4f}")
    print("\nAlso reported: gaps against errors still named in 50-word messages")
    for form in (None, "prose", "short", "json", "control"):
        test = lambda r: r["length"] == "short" and form in (None, r["format"])
        a, b = by_job(final["gap"], test), by_job(final["error"], test)
        d = [x - y for x, y in zip(a, b)]
        print(f"  {form or 'all':8} gaps {mean(a):.1%}, errors {mean(b):.1%}, difference {mean(d) * 100:+.0f} points, "
              f"95% interval {points(*interval(d))}")


if __name__ == "__main__":
    main(sys.argv[1])
