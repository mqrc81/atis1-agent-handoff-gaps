"""Copy raw logs from local/runs to data/runs without private details.

    uv run python -m agent_handoff_gaps.clean full

Only the fields listed in `clean_event` are kept. That drops session and request IDs, timestamps, the plan's
usage limits and encrypted reasoning. In the remaining text, the login name, the home folder, temporary folders
and the names listed in local/private.txt (one per line) are replaced. The script stops if anything private is
left, or if a cleaned log is read differently from its raw log.
"""
import json
import re
import shutil
import sys
from pathlib import Path

from .common import LOCAL, RAW, RUNS, _events, read_log

LOGIN = Path.home().name
UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
REPLACE = [
    (re.compile(rf"/Users/[\w.-]+/\.claude/projects/[\w-]+/{UUID}"), "/home/user/.claude/session"),
    (re.compile(r"/Users/[\w.-]+"), "/home/user"),
    (re.compile(r"/private/tmp/[a-z0-9_]{8}(?![\w-])"), "/private/tmp/job"),
    (re.compile(rf"^([a-z-](?:[rwxsStT-]{{3}}){{3}}[@+.]?\s+\d+ ){re.escape(LOGIN)}(?=\s)", re.M), r"\1user"),  # ls -l
]
PRIVATE = re.compile("|".join([
    UUID, r"[\w.+-]+@[\w-]+\.\w{2,}", r"/Users/", r"\b(?:req|msg|toolu)_\w{8,}", r"sk-ant-", r"\bsignature\b\W+[\w+/]{40}",
    r"rate_limit", r"utilization", r"session_id", rf"(?<=\d ){re.escape(LOGIN)}\s+(?:wheel|staff)\b"]))


def private_names():
    path = LOCAL / "private.txt"
    return [n for n in path.read_text().splitlines() if n.strip()] if path.exists() else []


def scrub(value, names):
    """Replace private details in a text, or in every text inside a list or dictionary."""
    if isinstance(value, dict):
        return {k: scrub(v, names) for k, v in value.items()}
    if isinstance(value, list):
        return [scrub(v, names) for v in value]
    if not isinstance(value, str):
        return value
    for pattern, new in REPLACE:
        value = pattern.sub(new, value)
    for name in sorted(names, key=len, reverse=True):
        # The same number of words, so that word counts stay right.
        new = "[name removed]" if " " in name else "[removed]"
        value = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", new, value, flags=re.I)
    return value


def clean_event(event, ids):
    """The published part of one log entry, or None."""
    pick = lambda d, *keys: {k: d[k] for k in keys if k in d}
    kind = event.get("type")
    if kind == "system" and event.get("subtype") == "init":
        return pick(event, "type", "subtype", "model", "claude_code_version", "tools", "permissionMode", "sandbox_enabled")
    if kind == "result":
        return pick(event, "type", "subtype", "is_error", "num_turns", "duration_ms", "total_cost_usd", "result") | {
            "usage": pick(event.get("usage") or {}, "input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")}
    if kind in ("assistant", "user"):
        message, blocks = event["message"], []
        content = message["content"]
        for b in [{"type": "text", "text": content}] if isinstance(content, str) else content:
            number = lambda i: ids.setdefault(i, f"tool-{len(ids) + 1}")
            if b["type"] == "text":
                blocks.append(pick(b, "type", "text"))
            elif b["type"] == "tool_use":
                blocks.append({"type": "tool_use", "id": number(b["id"]), **pick(b, "name", "input")})
            elif b["type"] == "tool_result":
                blocks.append({"type": "tool_result", "tool_use_id": number(b["tool_use_id"]), **pick(b, "content", "is_error")})
        if blocks:
            return {"type": kind, "message": {**pick(message, "model", "role"), "content": blocks}}
    return None


def clean_log(raw, names):
    ids = {}
    events = [scrub(e, names) for e in (clean_event(e, ids) for e in _events(raw)) if e]
    return "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events)


def private(text, names):
    """The first private detail in a text, or an empty string."""
    found = PRIVATE.search(text)
    if found:
        return found.group()
    return next((n for n in names if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", text, re.I)), "")


def clean_file(path, names):
    text = path.read_text()
    if path.suffix == ".txt":
        return scrub(text, names)
    if path.suffix == ".json":
        data = json.loads(text)
        data.pop("window", None)  # share of the plan's limits in use
        return json.dumps(scrub(data, names), indent=1, ensure_ascii=False)
    new = clean_log(text, names)
    before, after = read_log(text), read_log(new)
    same = all(scrub(getattr(before, k), names) == getattr(after, k) for k in ("text", "outputs", "error", "cost", "tokens_out"))
    if not same or [[n, scrub(i, names)] for n, i in before.calls] != [list(c) for c in after.calls]:
        raise SystemExit(f"{path}: the cleaned log is read differently")
    return new


def main(batch):
    names, count, size = private_names(), 0, 0
    files = [p for p in sorted((RAW / batch).glob("job*/**/*")) if p.suffix in (".txt", ".json", ".jsonl")]
    new = {p.relative_to(RAW): clean_file(p, names) for p in files}
    for path, text in new.items():
        if left := private(text, names):
            raise SystemExit(f"{path} still contains {left!r}, nothing was written")
    shutil.rmtree(RUNS / batch, ignore_errors=True)
    for path, text in new.items():
        (RUNS / path).parent.mkdir(parents=True, exist_ok=True)
        (RUNS / path).write_text(text)
        count, size = count + 1, size + len(text.encode())
    print(f"{batch}: {count} files, {size / 1e6:.1f} MB")


if __name__ == "__main__":
    for name in sys.argv[1:]:
        main(name)
