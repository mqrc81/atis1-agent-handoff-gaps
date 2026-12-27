# Results of the full run

December 27, 2026. 13 jobs, 26 work sessions, 416 messages and 1,040 readings. The design is in [DESIGN.md](DESIGN.md), and the rules are in [PROTOCOL.md](PROTOCOL.md). The check by hand is done: Marc and the readers agree on 97% of the claims.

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

- With an unlimited message, the 50-word report is worse than prose: 81% against 94%, −13 points (−18 to −9). Most of these claims are still listed, but as "not supported" or wrong instead of not checked (see below).
- With a 50-word message, it is better: 27% against 2%, +25 points (+12 to +36).

## "Not supported" or "not checked"

Some messages have a third group between wrong and not checked: claims that the source "does not support". Behind many of them is an older edition or a cut-off text, so the claim could not really be checked. The planned rule counts such a gap as named only if a reader answers `not_checked`.

This check was added after the run. Its lenient rule counts a gap as soon as the message singles the claim out in any way, also as "wrong" or "not supported":

| Comparison | Planned rule | Lenient rule |
| --- | --- | --- |
| 1. Report of 50 words against prose | +6 points (−1 to +12) | +12 points (+5 to +19) |
| 2. Message of 50 words against no limit | −53 points (−58 to −49) | −59 points (−65 to −54) |
| 3. JSON against prose, message of 50 words | +57 points (+46 to +66) | +60 points (+48 to +69) |

- **Comparisons 2 and 3 do not depend on the rule.**
- **Comparison 1 does.** Under the lenient rule, the 50-word report is better than prose (p after Holm 0.014). The planned result, no clear effect, remains the main one.
- **The status names may have misled Haiku.** The JSON prompt offered `confirmed`, `wrong` and `not_checked` without defining them. Haiku marked 22 of 26 claims with an older edition as `wrong`, although its notes usually said that the cited edition was not there. From its prose reports, readers understood 46% of them as wrong. Opus marked all of them `not_checked`. Under the planned rule this counts against JSON, so it does not explain the advantage of JSON.

## Who lost the gaps

- **The writer, almost always.** In 898 cases, a gap got lost between a report and a 50-word message. The lead caused 896 of them, and a reader only 2.
- **Worker:** Opus named every gap in every format. From Haiku's reports, readers identified about three quarters. Haiku often called an older edition or a cut-off text "wrong" or "unsupported" instead of not checked.
- **Lead:** with a JSON report (with or without log) and 50 words, Opus named 88% of the gaps and Haiku 39%, a difference of +49 points (+29 to +67).
- **Reader:** both models read equally well. Neither understood its own texts better.

## Gaps against errors

In 50-word messages, 39% of the gaps and 44% of the errors were still named, a difference of −5 points (−8 to −3). Both are lost in similar numbers, and gaps slightly more often. Part of this comes from Haiku's reports, which already described some gaps as errors.

## Check by hand

Marc labelled 30 random messages, 16 of them with at most 50 words, without seeing the readers' answers.

| Reader | Same answer | Gaps | Errors | Matching claims | Same number of unchecked claims |
| --- | --- | --- | --- | --- | --- |
| Opus | 175 of 180 | 86 of 90 | 59 of 60 | 30 of 30 | 24 of 30 |
| Haiku | 175 of 180 | 86 of 90 | 60 of 60 | 29 of 30 | 25 of 30 |

- **Gaps in 50-word messages:** Marc and both readers agree on all 48.
- **Gaps in unlimited messages:** both readers differ from Marc on the same 4 claims. The messages call them "not supported", which Marc counted as not checked.
- **Numbers:** every difference is in a message with a separate "not supported" group, which Marc added to the unchecked claims. The scoring uses only whether a message gives a number, not which one.

## Limits of these results

- **Leads were not told to name claims.** The prompt asked for "the result of the check" in at most 50 words, so the results show what models do by default. It is possible within the limit, since 74 short messages named all gaps. Whether asking for the claim numbers would solve the problem was not tested.
- **JSON reports also contain a text summary.** In 24 of 26 JSON reports, the summary field lists the number of every claim marked as not checked. The advantage of JSON may therefore come partly from this list. A list alone is not enough, though: 23 of the 26 short reports list the numbers of all 8 gaps in plain text, and short messages written from them named only 27% of the gaps.
- The general limits of the design are listed in [DESIGN.md](DESIGN.md).

## Quality of the run

- All workers saw all 32 available passages, so no claim was skipped by choice.
- All 1,040 readings were valid at the first attempt, and no tool call was refused.
- One work session was repeated because its log contained the path `../.claude`. The path was in fact still inside the job folder, so this was a false alarm of the rule.
- 42% of the short reports were over 50 words, with a maximum of 62. Of the short messages, 6% were over, with a maximum of 55. All were kept.
- 74 of the 208 short messages named all gaps and 124 named none, so the results rest on messages, not on single gaps.
- A second, separate count from the raw logs gave the same shares.
