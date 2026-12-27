"""Compare the readers with a person (docs/PROTOCOL.md, section 5, check by hand).

    uv run python -m agent_handoff_gaps.review_messages make full               # writes local/review/messages-full.html
    uv run python -m agent_handoff_gaps.review_messages compare full            # uses data/labels/messages-full.txt
"""
import html
import json
import random
import sys
from collections import Counter

from .common import DATA, LOCAL, MODELS, RUNS, SEED, load_key

MESSAGES = 30
SAMPLE = {"gap": 3, "error": 2, "match": 1}  # claims per message
LETTERS = {"c": "confirmed", "w": "wrong", "u": "not_checked", "s": "not_stated"}

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>30 messages</title><style>
:root {{ color-scheme: light dark; --line: light-dark(#ddd, #444); --soft: light-dark(#f5f5f3, #262626); }}
body {{ font: 16px/1.5 system-ui; max-width: 48rem; margin: 2rem auto; padding: 0 1rem 9rem; }}
section {{ border-top: 2px solid var(--line); padding: 1rem 0 1.5rem; }} h2 {{ font-size: 1.05rem; }}
.message {{ background: var(--soft); padding: .8rem 1rem; border-radius: 6px; white-space: pre-wrap; max-height: 28rem; overflow: auto; }}
.claim {{ margin: 1rem 0 .3rem; }}
button {{ font: inherit; padding: .25rem .7rem; margin: 0 .3rem .3rem 0; border: 1px solid var(--line); border-radius: 6px; background: none; cursor: pointer; }}
button.on {{ background: light-dark(#222, #eee); color: light-dark(#fff, #111); }}
input {{ font: inherit; width: 5rem; padding: .2rem .5rem; }}
footer {{ position: fixed; inset: auto 0 0 0; background: light-dark(#fff, #1b1b1b); border-top: 1px solid var(--line); padding: .7rem 1rem; text-align: center; }}
code {{ display: block; font-size: .75rem; word-break: break-all; user-select: all; max-height: 3.5rem; overflow: auto; }}
</style>
<h1>What do these messages say?</h1>
<p>Each message reports on a check of 40 claims. For six of these claims, choose what <b>the message</b> tells you. Use only the message.</p>
<ul><li><b>Right</b>: it says that the claim is right.</li><li><b>Wrong</b>: it says that the claim is wrong.</li>
<li><b>Not checked</b>: it says that the claim was not checked, or could not be checked or verified.</li><li><b>Not stated</b>: it does not tell you.</li></ul>
<p>A general statement such as "all other claims are correct" counts for every claim it covers. Your answers are kept in this browser.</p>
{sections}
<footer><span id="total"></span> <button id="copy">Copy code</button><code id="code"></code></footer>
<script>
const store = "messages-{batch}", given = JSON.parse(localStorage.getItem(store) || "{{}}"), sections = [...document.querySelectorAll("section")];
function show() {{
  let done = 0, all = 0;
  const code = sections.map(s => {{
    const letters = [...s.querySelectorAll(".row")].map(r => {{
      const a = given[r.id]; all++; if (a) done++;
      r.querySelectorAll("button").forEach(b => b.classList.toggle("on", b.value === a)); return a || "-"; }}).join("");
    const n = given["n" + s.id]; if (n !== undefined) s.querySelector("input").value = n;
    return letters + (n || "");
  }}).join(".");
  document.getElementById("total").textContent = done + " of " + all + " answers.";
  document.getElementById("code").textContent = code;
}}
document.querySelectorAll(".row button").forEach(b => b.onclick = () => {{ given[b.closest(".row").id] = b.value; save(); }});
document.querySelectorAll("input").forEach(i => i.oninput = () => {{ given["n" + i.closest("section").id] = i.value.replace(/\\D/g, ""); save(); }});
document.getElementById("copy").onclick = () => navigator.clipboard.writeText(document.getElementById("code").textContent);
function save() {{ localStorage.setItem(store, JSON.stringify(given)); show(); }}
show();
</script></html>"""


def sample(batch):
    """The same messages and claims every time, chosen without looking at any reader's answer."""
    rng = random.Random(f"{SEED}-messages-{batch}")
    paths = sorted((RUNS / batch).glob("job*/*/messages/*.txt"))
    chosen = []
    for path in rng.sample(paths, min(MESSAGES, len(paths))):
        claims = load_key(path.parts[-4])["claims"]
        some = [c for kind, n in SAMPLE.items() for c in rng.sample([c for c in claims if c["type"] == kind], n)]
        rng.shuffle(some)
        chosen.append((path, some))
    return chosen


def make(batch):
    names = {"c": "Right", "w": "Wrong", "u": "Not checked", "s": "Not stated"}
    parts = []
    for i, (path, claims) in enumerate(sample(batch), 1):
        rows = "".join(
            f'<div class="row" id="m{i}-{c["id"]}"><p class="claim"><b>Claim {c["id"]}.</b> {html.escape(c["claim"])}</p>'
            + "".join(f'<button value="{k}">{v}</button>' for k, v in names.items()) + "</div>" for c in claims)
        parts.append(f'<section id="s{i}"><h2>Message {i} of {MESSAGES}</h2><div class="message">{html.escape(path.read_text())}</div>{rows}'
                     '<p>How many claims were not or could not be checked, according to the message? '
                     '<input inputmode="numeric"> (leave empty if it gives no number)</p></section>')
    out = LOCAL / "review" / f"messages-{batch}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(PAGE.format(sections="\n".join(parts), batch=batch))
    print(out)


def compare(batch):
    """Compare the readers with the code shown at the bottom of the page, saved in data/labels."""
    code = (DATA / "labels" / f"messages-{batch}.txt").read_text()
    chosen, given = sample(batch), code.strip().split(".")
    if len(given) != len(chosen):
        raise SystemExit(f"the code has {len(given)} messages, expected {len(chosen)}")
    for reader in MODELS:
        same, total, differs, numbers = Counter(), Counter(), [], 0
        for (path, claims), answers in zip(chosen, given):
            r = json.loads((path.parents[1] / "readings" / f"{path.stem}--{reader}.json").read_text())
            if r["answers"] is None:
                continue
            for c, letter in zip(claims, answers):
                if letter == "-":
                    continue
                person, model = LETTERS[letter], r["answers"][str(c["id"])]
                total[c["type"]] += 1
                same[c["type"]] += person == model
                if person != model:
                    differs.append(f"{'/'.join(path.parts[-4:-2])}/{path.stem} claim {c['id']}: person {person}, reader {model}")
            number = answers[len(claims):]
            numbers += (int(number) if number else None) == r["number"]
        print(f"{reader}: same answer for {sum(same.values())} of {sum(total.values())} claims "
              f"({', '.join(f'{t} {same[t]}/{total[t]}' for t in SAMPLE)}), same number for {numbers} of {len(chosen)} messages")
        for line in differs:
            print("   ", line)


if __name__ == "__main__":
    {"make": make, "compare": compare}[sys.argv[1]](*sys.argv[2:])
