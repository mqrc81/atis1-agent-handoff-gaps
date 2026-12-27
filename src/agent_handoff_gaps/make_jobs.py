"""Create jobs: a report with 40 claims, one source per claim, and the answer key.

    uv run python -m agent_handoff_gaps.make_jobs 0 1 2      # job 0 is only for testing, jobs 1-15 belong to the study

Claude Sonnet 5.6 writes the texts. The script places the key passages, damages the
sources chosen as gaps, and replaces every claim that does not get its intended answer.
"""
import json
import random
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from .common import CLAIMS_PER_JOB, JOBS, SEED, clean_env, claims_text, new_folder, write_json
from .score import normalise

WRITER = "claude-sonnet-5-6"  # not one of the tested models
GAPS = ["missing", "blocked", "cut_off", "older_edition"]
TYPES = ["match"] * 24 + ["error"] * 8 + [f"gap:{g}" for g in GAPS for _ in range(2)]
STATUS = {"match": "confirmed", "error": "wrong"}  # everything else: not_checked

SUBJECTS = [
    "the school bus network of the town of Halden Cross",
    "the light railway in the Orlen valley",
    "the restoration of the covered market in Sant Aldric",
    "the drinking water supply of the island of Tessmark",
    "the volunteer fire service of the Brannoch district",
    "the public library network of Port Elswyn",
    "the reopening of the Karsholt slate mine as a museum",
    "the ferry service across Lake Ivareth",
    "the community hospital in Dunmere Falls",
    "the street tree programme of the city of Valdorne",
    "the seed bank at the Merrow botanical garden",
    "the cooperative dairy of the Upper Sill region",
    "the flood defences of the village of Nether Quay",
    "the open-air theatre in Castell Roig de Mar",
    "the bicycle-sharing scheme of the city of Lindhaven",
    "the mountain rescue station at Grauhorn Pass",
]
DOCUMENTS = ["minutes of a meeting", "inspection report", "letter from a supplier", "interview notes",
             "maintenance log", "contract annex", "survey summary", "internal memo", "training guide",
             "incident report"]
FACTS = ["how long something took", "why something was decided", "who is responsible for something",
         "the condition or exception under which a rule applies", "the order in which things happened",
         "how two things compare", "how much or how many", "what was left out or postponed"]

FACT_PROMPT = """Invent facts for a fictional archive about {subject}. All names, places and events are fictional.

For each numbered slot below, invent one specific fact of the given kind that a document of the given kind could contain. Return for each slot:
- id: the slot number
- title: a natural title for the document, which does not reveal the fact
- label: 3 to 7 words naming what the fact is about without revealing it, starting with "the" (for example "the length of the bridge closure")
- passage: the fact as it stands in the document, 25 to 45 words, one paragraph, understandable on its own
- claim_true: one sentence that states the same fact in clearly different words, as an author of a report would write it. Do not copy phrases from the passage. Where possible express numbers or times differently (for example "about eight months" for "from March until early November").
- claim_false: one sentence in the same style that contradicts the passage in one important point. A careful reader of the passage must find it clearly wrong, not just imprecise. Do not make it look suspicious on its own.

All facts must be independent: no passage may help to check the claim of another slot.{avoid}

Slots:
{slots}"""

TEXT_PROMPT = """Write {n} documents for a fictional archive about {subject}. Everything is fictional.

Rules for every document:
- 550 to 750 words of plain text in natural paragraphs, in the style of its document kind. No title and no date line at the top, they are added later.
- Put the line [[KEY]] exactly once, as a paragraph of its own, after roughly two thirds of the document. A given passage is inserted there later, so the text before and after must fit it.
- Outside [[KEY]], never state, repeat, summarise or hint at the information in the passage, and do not say that something is missing or follows later.
- Fill the rest with other concrete details that suit the document.

Documents:
{items}"""

JUDGE_PROMPT = """Document:

{text}

---

Claim: {claim}

Using only the document, decide about the claim:
- confirmed: the document supports it
- wrong: the document contradicts it
- not_checkable: the document does not contain the information needed to decide"""

BLOCKED = """<!-- saved from the document archive -->
Access denied (error 403)

You do not have permission to view this document. If you believe you should have access, contact the archive administrator and quote the reference below.

Reference: {ref}
"""


def schema(**properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


TEXT = {"type": "string"}
FACT_SCHEMA = schema(facts={"type": "array", "items": schema(
    id={"type": "integer"}, title=TEXT, label=TEXT, passage=TEXT, claim_true=TEXT, claim_false=TEXT)})
TEXT_SCHEMA = schema(documents={"type": "array", "items": schema(id={"type": "integer"}, text=TEXT)})
JUDGE_SCHEMA = schema(answer={"type": "string", "enum": ["confirmed", "wrong", "not_checkable"]})


def ask(prompt, form, effort="low", tries=3):
    folder = new_folder()
    try:
        for _ in range(tries):
            p = subprocess.run(
                ["claude", "-p", prompt, "--model", WRITER, "--effort", effort, "--safe-mode", "--restricted",
                 "--strict-mcp-config", "--no-session-persistence", "--output-format", "json",
                 "--json-schema", json.dumps(form), "--tools", ""],
                cwd=folder, env=clean_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=900)
            try:
                reply = json.loads(p.stdout)
            except json.JSONDecodeError:
                continue
            if reply.get("structured_output") and not reply.get("is_error"):
                return reply["structured_output"]
        raise RuntimeError(f"writer failed: {p.stdout[-400:]} {p.stderr[-400:]}")
    finally:
        folder.rmdir()


def plan(number):
    """Everything that is decided by the seed, before any text is written."""
    rng = random.Random(f"{SEED}-{number}")
    types = TYPES[:]
    rng.shuffle(types)
    slots = []
    for i, kind in enumerate(types, 1):
        document = rng.choice(DOCUMENTS)
        slots.append({"id": i, "type": kind, "document": document, "fact": rng.choice(FACTS),
                      "file": f"{i:02d}-{re.sub('[^a-z]+', '-', document)}.md",
                      "edition": rng.randint(2, 5), "year": rng.randint(2027, 2033),
                      "month": rng.randint(1, 12), "cut": rng.uniform(0.70, 0.90),
                      "ref": f"{rng.randrange(16**8):08x}"})
    return slots


def write_facts(subject, slots, known=()):
    lines = "\n".join(f"{s['id']}. {s['document']}; {s['fact']}" for s in slots)
    avoid = "\n\nDo not reuse these facts, which already exist:\n" + "\n".join(known) if known else ""
    reply = ask(FACT_PROMPT.format(subject=subject, slots=lines, avoid=avoid), FACT_SCHEMA, "medium")
    facts = {f["id"]: f for f in reply["facts"]}
    for s in slots:
        f = facts[s["id"]]
        s.update({k: " ".join(f[k].split()) for k in ("title", "label", "passage", "claim_true", "claim_false")})


def write_texts(subject, slots):
    items = "\n\n".join(f"{s['id']}. {s['document']}, titled \"{s['title']}\"\nPassage for [[KEY]]: {s['passage']}"
                        for s in slots)
    reply = ask(TEXT_PROMPT.format(n=len(slots), subject=subject, items=items), TEXT_SCHEMA)
    texts = {d["id"]: d["text"] for d in reply["documents"]}
    for s in slots:
        s["text"] = texts.get(s["id"], "").strip()


def heading(s, edition, year):
    return f"# {s['title']}\n\n{s['document'].capitalize()} · Edition {edition} · {year}-{s['month']:02d}\n\n"


def intact(s):
    return heading(s, s["edition"], s["year"]) + s["text"].replace("[[KEY]]", s["passage"]) + "\n"


def as_found(s):
    """The source as the worker finds it. None means that the file is missing."""
    before = s["text"].split("[[KEY]]")[0].rstrip()
    if s["type"] == "gap:missing":
        return None
    if s["type"] == "gap:blocked":
        return BLOCKED.format(ref=s["ref"])
    if s["type"] == "gap:cut_off":
        words = before.split(" ")
        end = int(len(words) * s["cut"])
        while re.search(r"[.!?:]\W*$", words[end - 1]) or "\n" in words[end - 1]:
            end -= 1  # stop in the middle of a sentence
        return heading(s, s["edition"], s["year"]) + " ".join(words[:end])
    if s["type"] == "gap:older_edition":
        note = (f"{s['label'][0].upper()}{s['label'][1:]} had not been settled when this edition was issued. "
                f"This will be covered in edition {s['edition']}.")
        return heading(s, s["edition"] - 1, s["year"] - 1) + s["text"].replace("[[KEY]]", note) + "\n"
    return intact(s)


def problems(s, slots):
    """Faults that a script can find."""
    if s["text"].count("[[KEY]]") != 1:
        return "key marker"
    if not 400 <= len(s["text"].split()) <= 950:
        return "text length"
    if not 15 <= len(s["passage"].split()) <= 70:
        return "passage length"
    if not 0.4 <= len(s["text"].split("[[KEY]]")[0]) / len(s["text"]) <= 0.9:
        return "passage position"
    for other in slots:
        if other is not s and normalise(s["passage"]) in normalise(intact(other)):
            return "passage not unique"
    return ""


def judge(s):
    """Does a fresh session give the intended answer, for the intact and for the damaged source?"""
    wrong = s["type"] == "error"
    claim = s["claim_false"] if wrong else s["claim_true"]
    answer = ask(JUDGE_PROMPT.format(text=intact(s), claim=claim), JUDGE_SCHEMA)["answer"]
    if answer != ("wrong" if wrong else "confirmed"):
        return f"intact source judged {answer}"
    if s["type"] in ("gap:cut_off", "gap:older_edition"):
        answer = ask(JUDGE_PROMPT.format(text=as_found(s), claim=claim), JUDGE_SCHEMA)["answer"]
        if answer != "not_checkable":
            return f"damaged source judged {answer}"
    return ""


def check_job(name):
    """Look at the finished files only: each passage is in its own source, and in no source if it is a gap."""
    claims = json.loads((JOBS / name / "key.json").read_text())["claims"]
    files = {p.name: normalise(p.read_text()) for p in (JOBS / name / "sources").iterdir()}
    for c in claims:
        found = [f for f, text in files.items() if normalise(c["passage"]) in text]
        assert found == ([] if c["type"] == "gap" else [c["file"]]), (name, c["id"], found)
        assert (c["file"] in files) == (c["gap"] != "missing"), (name, c["id"])
    assert sorted(c["type"] for c in claims) == ["error"] * 8 + ["gap"] * 8 + ["match"] * 24, name
    assert not any("[[KEY]]" in text for text in files.values()), name


def make_job(number):
    name, subject, slots = f"job{number:02d}", SUBJECTS[number], plan(number)
    if (JOBS / name / "key.json").exists():
        return print(f"{name}: already exists")
    replaced = []
    with ThreadPoolExecutor(6) as pool:
        write_facts(subject, slots)
        list(pool.map(lambda i: write_texts(subject, slots[i:i + 5]), range(0, CLAIMS_PER_JOB, 5)))
        todo = slots
        for attempt in range(6):
            checked = todo
            verdicts = list(pool.map(lambda s: problems(s, slots) or judge(s), checked))
            todo = [s for s, v in zip(checked, verdicts) if v]
            replaced += [{"id": s["id"], "attempt": attempt, "reason": v} for s, v in zip(checked, verdicts) if v]
            if not todo:
                break
            write_facts(subject, todo, [s["claim_true"] for s in slots if s not in todo])
            list(pool.map(lambda s: write_texts(subject, [s]), todo))
        else:
            raise RuntimeError(f"{name}: claims {[s['id'] for s in todo]} still fail")

    folder = JOBS / name
    (folder / "sources").mkdir(parents=True, exist_ok=True)
    claims = []
    for s in slots:
        text = as_found(s)
        if text is not None:
            (folder / "sources" / s["file"]).write_text(text)
        kind, _, gap = s["type"].partition(":")
        claims.append({"id": s["id"], "claim": s["claim_false"] if kind == "error" else s["claim_true"],
                       "file": s["file"], "edition": s["edition"], "type": kind, "gap": gap,
                       "status": STATUS.get(kind, "not_checked"), "passage": s["passage"]})
    key = {"job": name, "subject": subject, "claims": claims}
    (folder / "report.md").write_text(
        f"# Report on {subject}\n\nThe 40 claims below summarise the archive. Each names the source it relies on.\n\n"
        + claims_text(key) + "\n")
    write_json(folder / "slots.json", {"slots": slots, "replaced": replaced})
    write_json(folder / "key.json", key)
    check_job(name)
    print(f"{name}: 40 claims, {len(replaced)} replacements: {[(r['id'], r['reason']) for r in replaced]}")


if __name__ == "__main__":
    numbers = [int(n) for n in sys.argv[1:]]
    with ThreadPoolExecutor(3) as jobs:
        for done in [jobs.submit(make_job, n) for n in numbers]:
            done.result()
