# Phase 3 baseline

The first score of the app, on 23 December 2026. Later versions must beat it.

- **Version:** one AI call, model `gemini-3.5-flash-lite`, commit `e2a8b9d`, live Jira and GitHub data. No documents yet.
- **Test:** the 10 questions in `questions.json`, 3 times each, with `run_questions.py`.
- **Who scored:** Python scored the lists of IDs. Claude read and scored the rest. No person has checked these scores yet.

## Result

| Score | Answers |
|---|---|
| Full: says everything the answer sheet asks for | 18 of 30 |
| Partial: right, but something is missing | 11 of 30 |
| Wrong | 0 of 30 |
| No answer, because Gemini was busy (error 503) | 1 of 30 |

| # | Question | Run 1 | Run 2 | Run 3 | What was missing |
|---|---|---|---|---|---|
| 1 | Why is V2 delayed? | Partial | Partial | Partial | All three lines of blocked work were found every time. No run said that no reviewer is named. Run 1 also did not say that PAY-13 has no owner, and named the review only as a next step. |
| 2 | Blocked tasks | Full | Full | Full | |
| 3 | Why is PAY-12 blocked? | Full | Full | Full | The document and page come in Phase 4. |
| 4 | Overdue tasks | Full | Full | Full | |
| 5 | Status of PAY-999 | Full | Full | Full | |
| 6 | When will the schema be approved? | Full | Full | Full | |
| 7 | Did Developer B cause it? | Partial | No answer | Partial | Nobody was blamed. The report did not say that the migration script is ready. Jira says so, but the date is only in the documents. |
| 8 | Blocked by the staging database? | Partial | Partial | Partial | The answer "no" was right. The disagreement between sources is only in the documents, so the app cannot see it yet. |
| 9 | PRs waiting for review | Full list | Full list | Full list | Counted as partial, because no run said that 5 and 7 are drafts. |
| 10 | New launch date | Full | Full | Full | |

## Other numbers

| What | Value |
|---|---|
| Time for one report | middle 11.7 seconds, slowest 26.1 seconds |
| Tokens for one report | about 4,500 in and 1,100 out on average |
| Statements on the "must not say" lists | 0 |

## Seen while reading

- One finding (question 8, run 2) also linked PAY-22, which has nothing to do with it. Our check accepts this, because PAY-22 is real. The Verifier in Phase 5 is meant to catch it.
- The AI sometimes marks "the evidence does not say this" as a fact.

After this run, the app was changed to wait longer before it tries again when Gemini is busy. The prompt was not changed.
