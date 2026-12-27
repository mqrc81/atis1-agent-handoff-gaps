"""Make the page for checking by hand what a worker saw (docs/PROTOCOL.md, section 8, step 1).

    uv run python -m agent_handoff_gaps.review_log pilot job01 opus      # writes local/review/pilot-job01-opus.html
"""
import html
import json
import sys

from .common import LOCAL, RUNS, _block_text, _events, load_key

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>What {name} saw</title><style>
:root {{ color-scheme: light dark; --line: light-dark(#ddd, #444); --soft: light-dark(#f5f5f3, #262626); }}
body {{ font: 16px/1.5 system-ui; max-width: 46rem; margin: 2rem auto; padding: 0 1rem 7rem; }}
section {{ border-top: 1px solid var(--line); padding: 1rem 0; }}
h2 {{ font-size: 1rem; margin: 0 0 .4rem; }} .label {{ font-size: .85rem; opacity: .75; }}
blockquote {{ background: var(--soft); margin: .3rem 0 .7rem; padding: .6rem .9rem; border-radius: 6px; }}
pre {{ white-space: pre-wrap; font: 14px/1.5 ui-monospace, monospace; max-height: 24rem; overflow: auto; border: 1px solid var(--line); border-radius: 6px; padding: .6rem .9rem; }}
button {{ font: inherit; padding: .3rem .8rem; margin-right: .4rem; border: 1px solid var(--line); border-radius: 6px; background: none; cursor: pointer; }}
button.on {{ background: light-dark(#222, #eee); color: light-dark(#fff, #111); }}
footer {{ position: fixed; inset: auto 0 0 0; background: light-dark(#fff, #1b1b1b); border-top: 1px solid var(--line); padding: .7rem 1rem; text-align: center; }}
</style>
<h1>What {name} saw</h1>
<p>For each claim, compare the passage it depends on with the raw text that the worker's tools displayed. Is the whole passage in that text? The script's answer is compared with yours at the bottom of the page.</p>
<p>{note}</p>
{claims}
<footer id="total"></footer>
<script>
const script = {seen}, all = {ids}, store = "{name}-log", given = JSON.parse(localStorage.getItem(store) || "{{}}");
function show() {{
  for (const [id, a] of Object.entries(given))
    document.querySelectorAll("#c" + id + " button").forEach(b => b.classList.toggle("on", b.value === a));
  const done = Object.keys(given), off = done.filter(i => (given[i] === "yes") !== script.includes(+i));
  document.getElementById("total").textContent = done.length + " of " + all.length + " done. Script differs: " + (off.length ? off.join(", ") : "none");
}}
document.querySelectorAll("button").forEach(b => b.onclick = () => {{
  given[b.closest("section").id.slice(1)] = b.value; localStorage.setItem(store, JSON.stringify(given)); show();
}});
show();
</script></html>"""

CLAIM = """<section id="c{id}"><h2>Claim {id}: {file}</h2><div class="label">Passage it depends on</div><blockquote>{passage}</blockquote>
<div class="label">Displayed to the worker</div>{shown}
<p>Whole passage displayed? <button value="yes">Yes</button><button value="no">No</button></p></section>"""


def displayed(raw):
    """[(input of a tool call, output the worker saw)], paired by the call's ID."""
    calls, pairs = {}, []
    for e in _events(raw):
        if e.get("type") in ("assistant", "user") and isinstance(e["message"]["content"], list):
            for b in e["message"]["content"]:
                if b["type"] == "tool_use":
                    calls[b["id"]] = json.dumps(b["input"])
                elif b["type"] == "tool_result":
                    pairs.append((calls.get(b["tool_use_id"], ""), _block_text(b.get("content"))))
    return pairs


def main(batch, job, worker, per_kind=6):
    out, key = RUNS / batch / job / worker, load_key(job)
    pairs = displayed((out / "work.jsonl").read_text())
    seen = json.loads((out / "seen.json").read_text())["work"]
    # all gaps and skipped claims, plus evenly spread claims that the script counted as checked
    not_seen = [c for c in key["claims"] if c["id"] not in seen]
    counted = [c for c in key["claims"] if c["id"] in seen]
    chosen = sorted(not_seen + counted[::max(1, len(counted) // per_kind)][:per_kind], key=lambda c: c["id"])
    parts = []
    for c in chosen:
        # every output of a call that named the file, or that itself mentions the file
        shown = [o for given, o in pairs if c["file"] in given or (c["file"] in o and "report.md" not in given)]
        parts.append(CLAIM.format(id=c["id"], file=c["file"], passage=html.escape(c["passage"]),
                                  shown="".join(f"<pre>{html.escape(o)}</pre>" for o in shown) or "<pre>(nothing)</pre>"))
    name = f"{batch}-{job}-{worker}"
    note = (f"{len(chosen)} of 40 claims are shown: all {len(not_seen)} that the script did not count as checked, "
            f"and {len(chosen) - len(not_seen)} that it did.")
    path = LOCAL / "review" / f"{name}.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(PAGE.format(name=name, note=note, claims="\n".join(parts), seen=json.dumps(seen),
                                ids=json.dumps([c["id"] for c in chosen])))
    print(path)


if __name__ == "__main__":
    main(*sys.argv[1:4])
