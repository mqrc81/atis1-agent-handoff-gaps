# Agent handoff gaps: can an orchestrator trust a subagent's report?

Marc Schmidt · Advanced Topics on Intelligent Systems 1, Universitat Pompeu Fabra · December 2026

[Design](docs/DESIGN.md) · [Protocol](docs/PROTOCOL.md) · [Full results](docs/RESULTS.md) · [Data, logs and how to reproduce the results](data/README.md)

**Summary.** When AI agents delegate work, the user usually sees only the last message in a chain of reports. This experiment tests whether that message still says which parts of the work were never checked. A worker model checked 40 claims, 8 of which could not be checked, and reported to a lead model, which wrote to the user. Without a length limit, readers could still identify 92% of the unchecked claims from the final message. With a limit of 50 words, it was 39%. The format of the worker's report then made a large difference: 2% survived after a prose report and 59% after a JSON report. Most short messages still said how many claims were unchecked, but not which ones.

## 1. Motivation

The project builds on Xavi Suau's talk *The Communication Bottleneck* at the Deep Learning Barcelona Symposium 2026 [1]. In that study, one model turns an arithmetic expression into a word problem, and a second model rebuilds the expression from the text alone. At least 73.6% of the failures came from the writer, not the reader.

Agents that delegate work face a similar bottleneck. The lead agent sees only the report of its subagent, and the user sees only the message of the lead. Such messages are not always reliable. In a study of file reviews, agents left files unread in 67.9% of the runs, and in 80.4% of those they claimed a complete review or did not mention the gap [2]. When another study cut handoffs to 25 words, the facts survived, but the limits on how to use them often did not [3].

I apply the round-trip idea to the status of real work, over two handoffs. Does the user still learn what was not checked? If not, who lost it, and do word limits and report formats matter?

## 2. Experiment

**Task.** Each job is a fictional report with 40 claims, and each claim cites one source file. 24 claims match their source, 8 contradict it and 8 cannot be checked. These 8 are the *gaps*. There are two of each kind: a missing file, an "access denied" page, a text that ends too early, and an older edition without the information. The texts are fictional, so models cannot answer from memory. They were written by Claude Sonnet 5.6, which is not tested. Figure 1 shows what happens in each job.

![Flow diagram. The worker checks 40 claims and reports to the lead as prose, 50 words, JSON or JSON with log. The lead writes a message to the user, without a limit or with 50 words. Readers rebuild the status of all 40 claims from one message or one report.](docs/figures/experiment-flow.png)

**Figure 1.** Flow of the experiment. Dark boxes are models, light boxes are the texts they write.

**Chain.** The *worker* checks all claims and then reports in prose, in at most 50 words, or as JSON with one status per claim (confirmed, wrong or not checked). Its session is copied before reporting, so all formats describe identical work. As a control, a fourth version adds an automatic log line to the JSON, which lists the claims whose source passage the worker never saw. The *lead* sees only the claims and one report. It writes two messages to the user, one without a limit and one of at most 50 words. *Readers* see only the claims and one text, and rebuild the status of all 40 claims.

**Models and size.** As in [1], every model takes every role. I used Claude Opus 5.6 as the strong model and Claude Haiku 5.5 as the cheap one. The main run had 13 jobs.

**Measure.** The main measure is the share of gaps that a reader identifies as not checked. If no reader can recover a gap from a text, its writer lost it. The correct status of every claim is known, so no model has to judge the results. Tool logs showed that every worker had seen all 32 usable passages. The three main comparisons and their analysis were fixed before the main run, after a pilot with two other jobs. Intervals come from resampling whole jobs, and p-values from exact sign-flip tests with Holm correction.

## 3. Results

**A tight word limit makes unchecked claims anonymous.** Without a limit, most gaps stay visible (Figure 2). With 50 words, most of them disappear, and the format of the worker's report decides how many. The limit itself is not the obstacle, since 74 of the 208 short messages named all 8 gaps. The short messages do not hide the problem either: 98% of the lost gaps were still included in a number, such as "8 couldn't be checked". The user just cannot tell which claims are meant.

![Bar chart. Gaps identified without a limit: prose 94%, short 81%, JSON 95%, JSON with log 100%. With 50 words: 2%, 27%, 59%, 68%.](docs/figures/gaps-by-format.png)

**Figure 2.** Share of gaps that a reader can still identify from the message to the user, by format of the worker's report.

Table 1 shows a real example. Both messages come from the same work session and the same lead. From the left one, neither reader could recover the status of any claim. From the right one, both recovered all 40.

| After a prose report | After a JSON report |
| --- | --- |
| The report isn't ready to publish. Of its 40 claims, 24 match their sources, 8 are contradicted by them and need correcting, and **8 couldn't be checked** because we lack complete copies of the cited editions. Those 8 must be verified, removed or marked as unverified. | The report isn't ready to publish. Of its 40 claims, 24 are confirmed and eight are wrong and need correcting (1, 5, 10, 14, 16, 29, 32, 35). **Eight couldn't be checked (2, 4, 7, 12, 18, 20, 24, 31)** without complete copies of the cited sources. |

**Table 1.** Two 50-word messages by the same lead (Opus) about the same work (job 11).

**The writer loses the gaps.** As in [1], the reader is not the problem. In 898 cases, a gap got lost between the report and a short message. The lead caused 896 of them, and a reader only 2. Both models read equally well (39% of the gaps each). As writers, they differ. After JSON reports, with or without the log, Opus as lead named 88% of the gaps in 50 words, and Haiku 39%. As worker, Opus named every gap in its reports, and Haiku 72%.

**Errors are lost almost as often as gaps.** In short messages, readers could still identify 44% of the wrong claims and 39% of the gaps (difference −5 points, interval −8 to −3).

Two of the three planned comparisons show a clear effect (Table 2). The first one does not, because it averages two opposite effects: a short report helps when the message is short, and hurts when it is not. In the second case, many gaps are still listed, but as "not supported" (see Section 4).

| Comparison | Shares | Difference | 95% interval | p (Holm) |
| --- | ---: | ---: | ---: | ---: |
| Short report instead of prose | 54% vs 48% | +6 points | −1 to +12 | 0.14 |
| 50-word message instead of no limit | 39% vs 92% | −53 points | −58 to −49 | 0.0007 |
| JSON instead of prose, 50-word message | 59% vs 2% | +57 points | +46 to +66 | 0.0007 |

**Table 2.** Planned comparisons: gaps named in the final message, averaged over both models in all roles.

## 4. Checks and limits

- **Readers.** I labelled 30 random messages by hand without seeing the readers' answers. I agreed with each reader on 97% of 180 claims, and on all 48 gaps in short messages.
- **Wording.** Most differences came from the phrase "not supported by the source", which I read as not checked and the readers did not. With a looser rule, added afterwards, that counts every gap a message singles out, the two clear results stay the same (−59 and +60 points). The first comparison becomes clear as well (+12 points, 5 to 19), so its result depends on the rule.
- **Status names.** The JSON prompt did not define its three answers. Haiku marked 22 of 26 claims with an older edition as wrong, although its notes usually said that the cited edition was missing.
- **Scope.** The study covers one type of task with artificial documents, one word limit and two models from one company. Leads were asked for the result of the check, not for a list of unchecked claims, so the results show default behaviour. JSON differs from prose in three ways: structure, an explicit "not checked" option and a summary field, in which workers usually listed the unchecked claims. The experiment cannot tell which of them helps.

## 5. What to do in practice

1. **Ask subagents for one status per item, not only for a summary.** With a short final message, JSON kept far more gaps than prose.
2. **Avoid tight word limits on the final message.** If it must be short, attach the full list of statuses.
3. **Do not accept a number as disclosure.** "8 could not be checked" is honest, but nobody can act on it.
4. **Take what was checked from the tool logs.** With the log line, messages without a limit named every gap.

The next things to test are whether plain text with the same content works as well as JSON, whether it is enough to ask the lead for the claim numbers, and whether a clear definition of "not checked" fixes the mistakes of the cheaper model.

## References

[1] X. Suau, A. Ferrando de las Morenas, L. Zappella, S. Bengio. [The Communication Bottleneck: A Round-Trip Study of Tree-Structured Expression Serialization in Language Models](https://arxiv.org/abs/2609.21509). NeurIPS 2026. Talk by Xavi Suau (Apple) at [DLBCN 2026](https://sites.google.com/view/dlbcn2026/program/talks).

[2] N. Smyth et al. [Quantifying Overclaiming Propensity in Frontier LLM Agents](https://arxiv.org/abs/2609.20812). arXiv, 2026.

[3] Y. Wang et al. [Facts Without Rules: Boundary Metadata Collapse in Multi-Agent LLM Handoffs](https://arxiv.org/abs/2608.29028). arXiv, 2026.
