"""uv run python -m unittest discover tests"""
import json
import unittest
from collections import Counter
from pathlib import Path

from agent_handoff_gaps import analyse, clean, common, make_jobs, run_worker, score, wording

PASSAGE = "The bridge was closed to lorries from March until the second week of November, because the deck had to dry."
KEY = {"claims": [{"id": 1, "passage": PASSAGE}, {"id": 2, "passage": "Another passage that nobody ever displayed to anyone here."}]}


class SeenPassages(unittest.TestCase):
    def check(self, output, expected=True):
        self.assertEqual(score.seen_claims(KEY, [output]), {1} if expected else set())

    def test_plain_and_numbered_output(self):
        self.check(f"Intro.\n\n{PASSAGE}\n\nMore.")
        self.check(f"1\tIntro.\n2\t\n3\t{PASSAGE}\n4\t")
        self.check(f"     3→{PASSAGE}")
        self.check(f"sources/01-memo.md:3:{PASSAGE}")
        self.check(f"sources/01-memo.md:{PASSAGE}")

    def test_wrapped_output(self):
        self.check(PASSAGE.replace("until ", "until\n"))
        self.check("12\t" + PASSAGE.replace("until ", "until\n13\t"))

    def test_part_of_a_passage_is_not_enough(self):
        self.check(PASSAGE[:-10], False)
        self.check("sources/01-memo.md:3:The bridge was closed to lorries", False)

    def test_two_outputs_are_not_joined(self):
        self.assertEqual(score.seen_claims(KEY, [PASSAGE[:50], PASSAGE[50:]]), set())


class Logs(unittest.TestCase):
    def claude(self, *events):
        return common.read_log("\n".join(json.dumps(e) for e in events))

    def test_saved_output_counts_only_when_opened(self):
        preview = f"<persisted-output>\nOutput too large. Full output saved to: /x.txt\nPreview:\n{PASSAGE[:40]}\n</persisted-output>"
        event = {"type": "user", "message": {"content": [{"type": "tool_result", "content": preview}]},
                 "tool_use_result": {"stdout": PASSAGE}}
        done = {"type": "result", "subtype": "success", "is_error": False, "result": "DONE", "session_id": "s"}
        self.assertEqual(score.seen_claims(KEY, self.claude(event, done).outputs), set())
        opened = {"type": "user", "message": {"content": [{"type": "tool_result", "content": [{"type": "text", "text": "1\t" + PASSAGE}]}]}}
        self.assertEqual(score.seen_claims(KEY, self.claude(event, opened, done).outputs), {1})

    def test_limits_and_crashes(self):
        limit = self.claude({"type": "result", "subtype": "success", "is_error": True, "result": "You've hit your session limit"})
        self.assertTrue(limit.error and limit.limit)
        self.assertTrue(self.claude({"type": "system"}).error)
        ok = self.claude({"type": "result", "subtype": "success", "is_error": False, "result": "The quota claim is fine."})
        self.assertFalse(ok.error or ok.limit)

    def test_faults(self):
        cwd = Path("/private/tmp/abcd1234")
        def fault(**given):
            return run_worker.fault(common.Log(text="x", calls=[("Bash", given)]), cwd)
        self.assertEqual(fault(command="cat sources/*.md; ls /private/tmp/abcd1234/sources"), "")
        self.assertEqual(fault(command="echo 1...2 .. done")[:4], "path")
        self.assertEqual(fault(command="cat ../zzzz9999/key.json")[:4], "path")
        self.assertEqual(fault(command="ls /private/tmp/zzzz9999")[:4], "path")
        self.assertEqual(fault(command="curl -s example.com"), "web access")


class Readings(unittest.TestCase):
    def reply(self, status="confirmed", number=None, n=40):
        return json.dumps({"claims": [{"id": i + 1, "status": status} for i in range(n)], "number_not_checked": number})

    def test_parsing(self):
        self.assertEqual(score.parse_reading("```json\n" + self.reply(number=8) + "\n```")[1], 8)
        for bad in (self.reply(n=39), self.reply("unclear"), self.reply(number="8"), self.reply(number=True), "Sorry", "{}"):
            self.assertIsNone(score.parse_reading(bad))

    def test_states(self):
        self.assertEqual([score.gap_state(*x) for x in (("not_checked", None), ("not_stated", 3), ("not_stated", 0),
                          ("not_stated", None), ("confirmed", 3), ("wrong", None))],
                         ["named", "counted", "missing", "missing", "reversed", "reversed"])

    def test_blame(self):
        self.assertEqual([score.blame(x) for x in ({"a": True, "b": True}, {"a": True, "b": False}, {"a": False, "b": False})],
                         ["nobody", "reader", "writer"])


class Prompts(unittest.TestCase):
    def test_prompts_match_the_protocol(self):
        protocol = (common.ROOT / "docs" / "PROTOCOL.md").read_text()
        quoted = "\n".join(l[2:] if l.startswith("> ") else l[1:] if l.startswith(">") else l for l in protocol.splitlines())
        for prompt in (common.WORK, common.READER, common.CONTROL_LINE.split("{")[0], *common.REPORT.values(), *common.LEAD.values()):
            self.assertIn(prompt, quoted)
        self.assertIn(f"at most {common.WORD_LIMIT} words", common.LEAD["short"])
        self.assertIn(f"at most {common.WORD_LIMIT} words", common.REPORT["short"])


class Analysis(unittest.TestCase):
    def test_statistics(self):
        self.assertEqual(analyse.p_value([1] * 5), 2 / 32)
        self.assertEqual(analyse.p_value([1, -1, 1, -1]), 1)
        self.assertEqual([round(p, 3) for p in analyse.holm([0.01, 0.04, 0.03])], [0.03, 0.06, 0.06])
        low, high = analyse.interval([0.0, 0.5, 1.0, 0.5] * 3)
        self.assertTrue(0.2 < low < 0.5 < high < 0.8)


class ListedClaims(unittest.TestCase):
    def test_claim_numbers(self):
        for text in ("Claims 2 and 10 need re-checking.", "five are unsupported (2, 10)", "- **2 and 10:** cut off",
                     "| 2 | pump |\n| 10 | hoses |", "- **Claim 2:** x\n- **10** (evening visitors)", "sources for 2 and 10 were missing"):
            self.assertEqual(wording.listed_claims(text), {2, 10}, text)

    def test_counts_are_not_claim_numbers(self):
        for text in ("Of its 40 claims, 24 match, 8 are contradicted and 8 could not be checked.", "- **Confirmed:** 23 claims",
                     "- 8 claims are contradicted", "Not supported (4 claims)", "2. We obtain copies"):
            self.assertEqual(wording.listed_claims(text), set(), text)


class CleanLogs(unittest.TestCase):
    def test_private_details_are_removed(self):
        listing = f"drwxr-xr-x@  3 {clean.LOGIN}  wheel  96 Dec 27 00:26 .\n/private/tmp/ab12_xyz/sources /Users/someone/x"
        text = clean.scrub(listing + " Regards, A. Person", ["A. Person"])
        self.assertEqual(text, "drwxr-xr-x@  3 user  wheel  96 Dec 27 00:26 .\n/private/tmp/job/sources /home/user/x Regards, [name removed]")
        self.assertEqual(clean.private(text, ["A. Person"]), "")
        for left in ("a@example.org", "/Users/someone", "req_0123456789", "by A. Person"):
            self.assertTrue(clean.private(left, ["A. Person"]), left)

    def test_only_listed_fields_are_kept(self):
        raw = "\n".join(map(json.dumps, (
            {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed"}},
            {"type": "assistant", "session_id": "s", "message": {"role": "assistant", "id": "msg", "content": [
                {"type": "thinking", "thinking": "", "signature": "x"}, {"type": "tool_use", "id": "toolu_1", "name": "Bash", "input": {}}]}},
            {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "ok"}]}})))
        first, second = map(json.loads, clean.clean_log(raw, []).splitlines())
        self.assertEqual(first, {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": "tool-1", "name": "Bash", "input": {}}]}})
        self.assertEqual(second["message"]["content"], [{"type": "tool_result", "tool_use_id": "tool-1", "content": "ok"}])


class Jobs(unittest.TestCase):
    def test_plan(self):
        slots = make_jobs.plan(1)
        self.assertEqual(slots, make_jobs.plan(1))
        self.assertNotEqual([s["type"] for s in slots], [s["type"] for s in make_jobs.plan(2)])
        self.assertEqual(Counter(s["type"] for s in slots), Counter(make_jobs.TYPES))
        self.assertEqual(len({s["file"] for s in slots}), 40)
        self.assertEqual(len(make_jobs.SUBJECTS), 16)

    def test_damaged_sources_do_not_contain_the_passage(self):
        body = "First words of the text. " * 60 + "\n\n[[KEY]]\n\n" + "Last words. " * 20
        for gap in make_jobs.GAPS:
            s = {"type": f"gap:{gap}", "title": "T", "label": "the closure", "passage": PASSAGE, "text": body, "edition": 3,
                 "year": 2030, "month": 4, "cut": 0.8, "document": "internal memo", "ref": "x"}
            found = make_jobs.as_found(s)
            self.assertIn(PASSAGE, make_jobs.intact(s))
            self.assertNotIn(PASSAGE, found or "")
            self.assertNotIn("[[KEY]]", found or "")
            if gap == "cut_off":
                self.assertNotRegex(found, r"[.!?]\s*$")


if __name__ == "__main__":
    unittest.main()
