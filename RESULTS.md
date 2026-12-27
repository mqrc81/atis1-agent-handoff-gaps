# Results of the full run

December 27, 2026. 13 jobs, 26 work sessions, 416 messages and 1,040 readings. The design is in [README.md](README.md), and the rules are in [PROTOCOL.md](PROTOCOL.md). The check by hand is still open, so these results are preliminary.

## Main result

**A tight word limit makes unchecked claims anonymous, and the format of the worker's report decides how often.** Almost every short message still says that some claims were not checked. Whether it says which ones depends mostly on what the lead received.

Share of planted gaps that a reader could still identify:

| Worker's report | In the report | In the message, no limit | In the message, 50 words |
| --- | --- | --- | --- |
| Prose | 88% | 94% | 2% |
| 50 words | 84% | 81% | 27% |
| JSON | 86% | 95% | 59% |
| JSON with log | 90% | 100% | 68% |

## Main comparisons

These were fixed before the run. The share is that of planted gaps named in the final message.

| Comparison | Shares | Difference (95% interval) | p after Holm |
| --- | --- | --- | --- |
| 1. Report of 50 words against prose | 54% against 48% | +6 points (−1 to +12) | 0.14 |
| 2. Message of 50 words against no limit | 39% against 92% | −53 points (−58 to −49) | 0.0007 |
| 3. JSON against prose, message of 50 words | 59% against 2% | +57 points (+46 to +66) | 0.0007 |

**The first comparison shows no clear overall effect, but it averages two opposite ones.** This split was not planned as a test:

- With an unlimited message, the 50-word report is worse than prose: 81% against 94%, −13 points (−18 to −9).
- With a 50-word message, it is better: 27% against 2%, +25 points (+12 to +36).

## Who lost the gaps

- **The writer, almost always.** When a 50-word message no longer named a gap, neither reader could recover it, except in 1% of the cases with one format.
- **Worker:** Opus named every gap in every format. From Haiku's reports, readers identified about three quarters. Haiku often called an older edition or a cut-off text "wrong" or "unsupported" instead of not checked.
- **Lead:** with a JSON report (with or without log) and 50 words, Opus named 88% of the gaps and Haiku 39%, a difference of +49 points (+29 to +67).
- **Reader:** both models read equally well. Neither understood its own texts better.

## Gaps against errors

In 50-word messages, 39% of the gaps and 44% of the errors were still named, a difference of −5 points (−8 to −3). Both are lost in similar numbers, and gaps slightly more often. Part of this comes from Haiku's reports, which already described some gaps as errors.

## Quality of the run

- All workers saw all 32 available passages, so no claim was skipped by choice.
- All 1,040 readings were valid at the first attempt, and no tool call was refused.
- One work session was repeated because its log contained the path `../.claude`. The path was in fact still inside the job folder, so this was a false alarm of the rule.
- 42% of the short reports were over 50 words, with a maximum of 62. Of the short messages, 6% were over, with a maximum of 55. All were kept.
- 74 of the 208 short messages named all gaps and 124 named none, so the results rest on messages, not on single gaps.
- A second, separate count from the raw logs gave the same shares.
