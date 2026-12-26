# A better answer to "Why is this project delayed?"

Measured on 26 December 2026, with `gemini-3.5-flash-lite` and live data. When I tried the app by hand, the answer to this question was mostly a list of late tasks. So the instructions of the Analyst and the Planner were changed three times, and measured after each change.

- **Question:** "Why is Payment Platform V2 delayed?", 8 times for each version, short answer only.
- **Who scored:** Claude read and scored every answer. No other person has checked these scores.

| The short answer says | Before `9a76db7` | First change `92c3323` | Second change `adc24fa` | Third change `a0071d4` |
|---|---|---|---|---|
| The rollback plan is missing | 5 | 0 | 8 | 8 |
| It has no owner | 4 | 8 | 8 | 8 |
| It holds up the approval **and** the migration | 3 | 8 | 2 | 1 |
| The sandbox keys are missing | 6 | 8 | 8 | 8 |
| The webhook code waits for a review | 7 | 8 | 8 | 8 |
| **Points** | **25 of 40** | **32 of 40** | **34 of 40** | **33 of 40** |
| Mostly a list of tasks | 3 of 8 | 0 of 8 | 0 of 8 | 0 of 8 |

The first change named tasks only by number, such as "PAY-13", so it never said "rollback plan". The third change names the approval or the migration in every answer, but both in only 1 of 8.

By the strict rule for the whole report, which wants every task that is held up, 1 of 8 was full before and 0 of 8 after the third change. The others were partial, and none was wrong.

## Did anything else get worse?

| | First change | Second change | Third change |
|---|---|---|---|
| Questions 1 to 10, full | 15 of 20 | 24 of 30 | 13 of 15 |
| Questions 11 to 20, full | 19 of 20 | 28 of 30 | not measured |
| Wrong | 0 | 0 | 0 |

**Not finished:** the free AI limit of the day ran out during the check of the third change.

## Found while reading

- 3 of 72 reports after the second change showed codes such as "(E34)" to the reader. Plain code now removes them. After that, 0 of 23 reports had one.
- One answer said "No" where the sources only say nothing (question 13). The instructions now ask for "No source says so". **Not measured yet.**
- One answer to question 7 said that a person "missed the due date". The instructions now forbid this more clearly. **Not measured yet.**
