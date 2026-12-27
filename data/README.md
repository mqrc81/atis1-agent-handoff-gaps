# Data and logs

| Folder | Content |
| --- | --- |
| `jobs/job01` to `job15` | Materials. `report.md` has the 40 claims, `sources/` the files the worker saw, `key.json` the correct answers and `slots.json` the undamaged sources. `job00` was only used for testing |
| `runs/full` | The main run (jobs 3 to 15) |
| `runs/pilot1`, `runs/pilot2` | The two pilots (jobs 1 and 2) |
| `labels` | The labels from the check by hand |

Each run has one folder per job and worker model:

| File | Content |
| --- | --- |
| `work.jsonl` | Log of the work session: every tool call and what the model saw |
| `report-<format>.jsonl`, `reports/` | The worker's reports, as logs and as text |
| `messages/<format>--<lead>--<length>` | The lead's messages to the user, as logs and as text |
| `readings/<text>--<reader>.json` | The status that a reader gave each claim, with logs in `readings/logs` |
| `seen.json` | The claims whose key passage the worker saw |
| `*.discarded1.jsonl` | The log of a repeated session |

## Reproduce the results

The scripts need [uv](https://docs.astral.sh/uv/) and no other packages. Run them from the root of the repository:

```bash
uv run python -m agent_handoff_gaps.analyse full                   # the three main comparisons
uv run python -m agent_handoff_gaps.score full                     # all tables, also for pilot2
uv run python -m agent_handoff_gaps.wording full                   # the lenient rule
uv run python -m agent_handoff_gaps.review_messages compare full   # agreement with the labels
uv run python -m unittest discover tests
```

`pilot1` has an earlier design with only one message per report, so the scoring script does not read it.

## Repeat the experiment

This needs macOS, Claude Code 2.1.357 and a Claude account. The main run used about $47 at API prices.

```bash
uv run python -m agent_handoff_gaps.run_worker myrun 3 4 5   # work sessions and reports for jobs 3 to 5
uv run python -m agent_handoff_gaps.run_messages myrun       # messages and readings
uv run python -m agent_handoff_gaps.clean myrun              # from local/runs (raw, ignored by git) to data/runs
uv run python -m agent_handoff_gaps.score myrun
```

New jobs are written with `uv run python -m agent_handoff_gaps.make_jobs 16`.

## What was removed from the logs

`clean.py` keeps only the model, settings, messages, tool calls, tool output, token counts, duration and cost. It leaves out session and request IDs, timestamps, the usage limits of the account and encrypted reasoning. In the remaining text, the login name, home folder and temporary folders are replaced. In one message, the name of the account holder is replaced with `[name removed]`.
