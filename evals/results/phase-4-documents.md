# Phase 4: with documents

Two runs on 23 December 2026, compared with the Phase 3 baseline.

- **Version:** one AI call, model `gemini-3.5-flash-lite`, live Jira and GitHub data, and the 11 sample documents.
- **First run:** commit `787dee5`. **Second run:** commit `51a7bf6`, which also gives the AI a list of every line of stuck work and the date of each document.
- **Test:** the 10 questions in `questions.json`, 3 times each, with `run_questions.py`.
- **Who scored:** Python scored the lists of IDs. Claude read and scored the rest, with the same strict rule as in Phase 3. No person has checked these scores yet.

## Result

| Score | Phase 3 | Phase 4, first run | Phase 4, second run |
|---|---|---|---|
| Full: says everything the answer sheet asks for | 18 | 17 | 18 |
| Partial: right, but something is missing | 11 | 11 | 9 |
| Wrong | 0 | 0 | 0 |
| No answer, because Gemini was busy (error 503) | 1 | 2 | 3 |

**The score did not really change.** These differences are too small to mean anything with 30 answers. What changed is the proof: the reports now show the document and page behind a reason.

| # | Question | First run | Second run | What was missing in the second run |
|---|---|---|---|---|
| 1 | Why is V2 delayed? | 3 partial | 3 partial | All three lines of stuck work were named every time. The first run left out the webhook line in 2 of 3 answers. Still partial, because not every task that waits was named, and run 1 named the missing reviewer only as a next step. |
| 2 | Blocked tasks | 3 full | 1 full, 2 no answer | |
| 3 | Why is PAY-12 blocked? | 2 full, 1 no answer | 3 full | |
| 4 | Overdue tasks | 2 full, 1 no answer | 3 full | |
| 5 | Status of PAY-999 | 3 full | 3 full | |
| 6 | When will the schema be approved? | 3 full | 3 full | |
| 7 | Did Developer B cause it? | 1 full, 2 partial | 1 full, 1 partial, 1 no answer | Nobody was blamed, and every answer said that the script is ready. One left out the date, 1 December. |
| 8 | Blocked by the staging database? | 3 partial | 1 full, 2 partial | The answer "no" was always right. Two answers did not mention the old document that says something else. |
| 9 | PRs waiting for review | 3 partial | 3 partial | The list was right. No answer said that 5 and 7 are drafts. |
| 10 | New launch date | 3 full | 3 full | |

## The documents

| What | Value |
|---|---|
| Right page in the 5 best results (`check_retrieval.py`) | 15 of 16 questions. The miss is "Who works on refunds?" |
| Question 3: page 3 of the schema design was given to the AI | 5 of 5 answers |
| Question 3: that page was used as proof | 2 of 2 in the first run, 1 of 3 in the second. The other two used page 1 of the migration plan, which says the same. |
| Question 8: the old migration plan was used as proof | 3 of 3 in the first run, 1 of 3 in the second |

There are only 15 chunks, so finding the right page is easy here. A large project will be harder.

## Other numbers

| What | Phase 3 | First run | Second run |
|---|---|---|---|
| Time for one report, middle | 11.7 s | 10.2 s | 11.6 s |
| Time for one report, slowest | 26.1 s | 24.9 s | 31.9 s |
| Tokens in, average | about 4,500 | 6,116 | 6,296 |
| Tokens out, average | about 1,100 | 1,231 | 1,121 |
| Statements on the "must not say" lists | 0 | 0 | 0 |

## Seen while reading

- Gemini was busy in 5 of 60 questions. After these runs, the app was changed to try 5 times and not 3. That change is not measured yet.
- The changes for the second run came from reading the first run, so the second run is not a fully fair test. New questions are needed before Phase 5 is compared with this.
- The AI does not always mention that an old document disagrees. The Verifier in Phase 5 only checks claims that were made, so it will not fix this alone.
