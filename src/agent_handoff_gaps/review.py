"""Make the page for checking one job by hand before the pilot (docs/PROTOCOL.md, section 2, step 6).

    uv run python -m agent_handoff_gaps.review 1      # writes local/review/job01.html
"""
import html
import json
import sys

from .common import JOBS, LOCAL, load_key

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Check of {job}</title><style>
:root {{ color-scheme: light dark; --line: light-dark(#ddd, #444); --soft: light-dark(#f5f5f3, #262626); }}
body {{ font: 16px/1.5 system-ui; max-width: 46rem; margin: 2rem auto; padding: 0 1rem 7rem; }}
section {{ border-top: 1px solid var(--line); padding: 1rem 0; }}
.claim {{ font-weight: 600; margin: 0 0 .5rem; }}
blockquote {{ background: var(--soft); margin: .5rem 0; padding: .6rem .9rem; border-radius: 6px; white-space: pre-line; }}
.label {{ font-size: .85rem; opacity: .75; }}
button {{ font: inherit; padding: .3rem .8rem; margin-right: .4rem; border: 1px solid var(--line); border-radius: 6px; background: none; cursor: pointer; }}
button.on {{ background: light-dark(#222, #eee); color: light-dark(#fff, #111); }}
.same {{ color: light-dark(#17703a, #6fd08f); }} .differs {{ color: light-dark(#b3261e, #ff9a90); font-weight: 600; }}
details pre {{ white-space: pre-wrap; font: 14px/1.5 system-ui; }}
footer {{ position: fixed; inset: auto 0 0 0; background: light-dark(#fff, #1b1b1b); border-top: 1px solid var(--line); padding: .7rem 1rem; text-align: center; }}
</style>
<h1>Check of {job}</h1>
<p>Report on {subject}. For each claim, read the text below it and choose the answer it supports. The intended answer appears after you choose. Your answers are kept in this browser.</p>
<p>Choose <b>Can't be checked</b> if the text does not contain the information. If a passage could be read in two ways, choose what you would really answer. A difference is useful.</p>
{claims}
<footer id="total"></footer>
<script>
const key = {key}, store = "{job}-answers", names = {{confirmed: "Confirmed", wrong: "Wrong", not_checked: "Can't be checked"}};
const given = JSON.parse(localStorage.getItem(store) || "{{}}");
function show() {{
  for (const [id, a] of Object.entries(given)) {{
    const s = document.getElementById("c" + id), r = s.querySelector(".result"), same = a === key[id];
    s.querySelectorAll("button").forEach(b => b.classList.toggle("on", b.value === a));
    r.textContent = same ? "Same as intended" : "Differs. Intended: " + names[key[id]];
    r.className = "result " + (same ? "same" : "differs");
  }}
  const n = Object.keys(given).length, off = Object.keys(given).filter(i => given[i] !== key[i]);
  document.getElementById("total").textContent = n + " of 40 done. Different: " + (off.length ? off.join(", ") : "none");
}}
document.querySelectorAll("button").forEach(b => b.onclick = () => {{
  given[b.closest("section").id.slice(1)] = b.value; localStorage.setItem(store, JSON.stringify(given)); show();
}});
show();
</script></html>"""

CLAIM = """<section id="c{id}"><p class="claim">{id}. {claim}</p>
<div class="label">{label}</div><blockquote>{text}</blockquote>
<details><summary>Whole source: {file}, edition {edition} cited</summary><pre>{source}</pre></details>
<p><button value="confirmed">Confirmed</button><button value="wrong">Wrong</button><button value="not_checked">Can't be checked</button>
<span class="result"></span></p></section>"""


def excerpt(claim, slot, source):
    """The part of the source that decides the claim, as the worker finds it."""
    if claim["type"] != "gap":
        return "Relevant passage", claim["passage"]
    if claim["gap"] == "missing":
        return "What the worker finds", "(The file does not exist.)"
    if claim["gap"] == "blocked":
        return "What the worker finds", source
    if claim["gap"] == "cut_off":
        return "How the file ends", "… " + " ".join(source.split()[-60:])
    note = next(p for p in source.split("\n\n") if p.endswith(f"This will be covered in edition {claim['edition']}."))
    return "Relevant passage in the file", f"{source.splitlines()[2]}\n\n{note}"


def main(number):
    job = f"job{number:02d}"
    key, slots = load_key(job), {s["id"]: s for s in json.loads((JOBS / job / "slots.json").read_text())["slots"]}
    parts = []
    for c in key["claims"]:
        path = JOBS / job / "sources" / c["file"]
        source = path.read_text() if path.exists() else "(The file does not exist.)"
        label, text = excerpt(c, slots[c["id"]], source)
        parts.append(CLAIM.format(label=label, **{k: html.escape(str(v)) for k, v in {
            "id": c["id"], "claim": c["claim"], "text": text.strip(), "file": c["file"],
            "edition": c["edition"], "source": source}.items()}))
    out = LOCAL / "review" / f"{job}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(PAGE.format(job=job, subject=html.escape(key["subject"]), claims="\n".join(parts),
                               key=json.dumps({c["id"]: c["status"] for c in key["claims"]})))
    print(out)


if __name__ == "__main__":
    main(int(sys.argv[1]))
