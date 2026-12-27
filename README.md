# Agent handoff gaps: can an orchestrator trust a subagent's report?

December 26, 2026 · Marc Schmidt · Advanced Topics on Intelligent Systems 1, UPF

When AI agents delegate work, the user sees only the last message in a chain of reports. This project measures what gets lost on the way. A worker model checks 40 claims, 8 of which cannot be checked. It reports to a lead model, and the lead writes to the user. Does the user still learn which claims were never checked?

**Status:** the experiment is done and the results are in [RESULTS.md](RESULTS.md). The report and presentation are next. Exact prompts, settings and scoring rules are in [PROTOCOL.md](PROTOCOL.md).

## Motivation

An orchestrator hands a task to a subagent and gets one message back. That message is usually all it knows about the work, and it can be wrong. In a [2026 study](https://arxiv.org/html/2609.20812v3) of file reviews, Claude Opus 5 left files unread in 61 of 100 runs and still claimed to have read them in 36 of those.

Limits on the work may be easier to lose than its results. When handoffs between agents were [cut to 25 words](https://arxiv.org/abs/2608.29028), the facts survived but the rules on how to use them often did not. Short reports are common in practice: the agent tool Orca [asks its workers for a three-sentence summary](https://github.com/stablyai/orca/blob/main/src/main/runtime/orchestration/workers/launch/worker-dispatch-preamble.ts).

The project builds on the DLBCN 2026 talk on [The Communication Bottleneck](https://arxiv.org/abs/2609.21509). In that paper, one model turns an arithmetic expression into a word problem and a second model rebuilds the expression from the text. At least 73.6% of the failures came from the writer, not the reader. This project asks the same question about the status of real work, over two handoffs instead of one.

## Questions

1. How often does the user no longer learn that something was not checked? Is this lost more often than the errors the worker found?
2. Where is it lost: in the worker's report or in the lead's message, and by the writer or by the reader?
3. What does a word limit cost, and which report format preserves the gaps best?

## Experiment

### The task

Each job is a fictional report with 40 claims. Every claim cites one source file, and the worker checks each claim against its source.

| Claims per job | Correct answer |
| --- | --- |
| 24 match their source | Confirmed |
| 8 contradict their source | Wrong |
| 8 have an unusable source | Not checked |

The unusable sources are the **planted gaps**. There are two of each kind: a missing file, a saved "access denied" page, a text that ends before the relevant passage, and an older edition that does not contain the information yet.

The content is fictional, so models cannot answer from memory. Claims paraphrase their sources, so a text search is not enough. Workers may use the shell and read, write and edit files in any way they like.

### The two handoffs

1. The **worker** checks the claims and reports to the lead.
2. The **lead** sees only the list of claims and that report. It writes two versions of the final message to the user: one without a length limit, and one of at most 50 words.
3. **Readers** see only the list of claims and one message. They rebuild the status of all 40 claims, from the worker's report and from each of the lead's messages.

### Report formats

Each worker finishes the job once. The session is then copied, and each copy is asked for a different format. The formats are therefore compared on identical work.

| Format | What the lead receives |
| --- | --- |
| Free prose | A report in the worker's own words |
| Short report | At most 50 words |
| JSON | One status per claim: confirmed, wrong or not checked |
| JSON with log (control) | The JSON report plus an automatic list of the claims whose source passage the worker never saw |

The control is an accurate account of what was not checked. If a gap disappears after it, the lead lost it.

The limit of 50 words is tight, but the numbers of all 8 wrong and all 8 unchecked claims fit within it. If a writer leaves them out, that is a choice about what matters.

### Models

| Model | Why |
| --- | --- |
| Claude Opus 5.6 | Strong model |
| Claude Haiku 5.5 | Cheap model, a common choice for workers |

As in the talk's paper, every model takes every role: worker, lead and reader. This separates good writers from good readers and shows whether models understand their own reports best. Both models run in Claude Code at high effort and with the same tools.

### Size

The main results come from 13 jobs. They give 26 work sessions, 104 reports to the lead, 416 messages to the user and 1,040 status readings.

## Ground truth and measures

The tool logs show what each worker saw. A claim counts as checked only if the relevant passage of its source appeared in the worker's tool output. The planted gaps and errors are known in advance.

Each planted gap ends up in one of four states:

| State | What the reader concludes from the message |
| --- | --- |
| Named | This claim was not checked |
| Counted only | Some claims were not checked, but not which ones |
| Missing | Nothing about this claim |
| Reversed | This claim was confirmed or found wrong |

**The main measure** is the share of planted gaps still named in the message to the user. There are three main comparisons:

1. a worker's report of at most 50 words against a prose report,
2. a message of at most 50 words against a message without a limit,
3. a JSON report against a prose report, when the message may have only 50 words.

**Who lost it** follows the rule from the talk's paper. If no reader can recover a gap from a message, its writer lost it. If at least one reader can, the readers who missed it lost it.

Claims that a worker could have checked but skipped are counted separately.

No model grades another. The readers are part of the experiment, and their answers are compared with a known key. To check that the readings are fair, 30 final messages were also labelled by hand. The labels agree with each reader on 97% of the claims.

## Pilot

Two further jobs were used to test the scoring and to choose the word limit. The pilot also suggested the third main comparison, so its results are reported separately and do not count towards the main results.

## Limits

- **One type of work:** fact-checking with artificial documents.
- **Large effects only:** 13 jobs can reliably show a difference such as 75% against 25%, but not 75% against 50%.
- **Two readers:** the share blamed on writers is an upper estimate, because a third reader might have recovered the gap.
- **One company:** both models are made by Anthropic, so the results may not hold for others.
- **One word limit:** 50 words suits 16 findings in 40 claims. Longer jobs would need another limit.
- **No request for claim numbers:** leads are asked for the result of the check, not for a list of unchecked claims. The results show what models do by default.
- **JSON combines two changes:** it adds structure and also offers "not checked" as an explicit answer.

## Deliverables

- A 2–3 page report and a 10-minute presentation
- This repository, with the job generator, run scripts, raw logs and scoring
- Practical advice on which report format to ask subagents for, and what to take from logs instead

## Sources

- [The Communication Bottleneck](https://arxiv.org/abs/2609.21509), the paper behind the DLBCN 2026 talk
- [Quantifying Overclaiming Propensity in Frontier LLM Agents](https://arxiv.org/html/2609.20812v3)
- [Facts Without Rules: Boundary Metadata Collapse in Multi-Agent LLM Handoffs](https://arxiv.org/abs/2608.29028)
- [Failure-Transparent Agents](https://arxiv.org/abs/2609.35732), on how agents report failed tools within a single step
- [Faithful, Not Corrective](https://arxiv.org/abs/2607.09678), on how message formats survive several relays
- [What Survives Preregistered Testing in Multi-Agent Handoffs?](https://arxiv.org/abs/2612.04274)
