# Phase 5: the workflow with a Planner and a Verifier

Measured on 24 December 2026 with live Jira and GitHub data and the 11 sample documents.

**In short:** on 10 new questions, the new steps did not give better scores, because the old version already got every question right. In a separate test, the Verifier accepted none of 14 sentences that were false on purpose. An answer now takes about twice as long.

## Test 1: 10 new questions

- **Questions:** `new_questions.json`, 3 times each. They were written before the code and prompts of Phase 5.
- **Versions:** all four use the code of commit `4e28db4`. "Old" turns the Planner and the Verifier off, which is one AI call, as in Phase 4.
- **Who scored:** Claude read and scored every answer with one strict rule. No other person or model has checked these scores.

| | Old | + Planner | + Planner and Verifier | Same, `gemini-3.1-flash-lite` |
|---|---|---|---|---|
| Fully right | 30 of 30 | 30 of 30 | 30 of 30 | 28 of 30 |
| Partly right | 0 | 0 | 0 | 2 |
| Wrong | 0 | 0 | 0 | 0 |
| No answer | 0 | 0 | 0 | 0 |
| Time, middle | 7.0 s | 11.8 s | 15.3 s | 10.1 s |
| Time, slowest | 16.4 s | 25.0 s | 32.7 s | 73.4 s |
| AI calls, average | 1.0 | 2.0 | 3.0 | 3.1 |
| Tokens in / out, average | 7,027 / 1,169 | 6,759 / 1,333 | 8,565 / 1,567 | 9,549 / 1,136 |

The first three columns use `gemini-3.5-flash-lite`, the default model.

I also read each finding next to its proof. This was not done for the Planner version.

| Findings that their proof does not back | Old | + Planner and Verifier | Same, `gemini-3.1-flash-lite` |
|---|---|---|---|
| The proof does not say it | 1 of 82 | 0 of 103 | 7 of 123 |
| Probably true, but it speaks about more sources than it names | 1 | 5 | 2 |

One finding in 82 against none in 103 is too small a difference to prove anything.

## Test 2: the Verifier alone

`check_verifier.py` gives the Verifier 14 true and 14 false claims that we wrote ourselves, 3 times each. Commit `b620d79`.

| | `gemini-3.5-flash-lite` | `gemini-3.1-flash-lite` |
|---|---|---|
| False claims removed | 29 of 42 | 37 of 42 |
| False claims kept, with the label "Weak proof" | 13 of 42 | 5 of 42 |
| False claims accepted | 0 of 42 | 0 of 42 |
| True claims accepted | 42 of 42 | 42 of 42 |

An earlier try of this test stopped halfway because Jira could not be read. It is not counted here.

## What we learned

- **The Planner did not improve any score here.** It costs one more call and about 5 seconds. Harder questions are needed to see if it helps.
- **The Verifier catches clear mistakes, but it is soft on made-up causes.** "The launch was missed because partial refunds were added" was marked weak and not removed, in 6 of 6 tries. The page shows the label and the reason.
- **Real answers are harder than Test 2.** With `gemini-3.1-flash-lite`, the Verifier passed 7 findings that their proof does not say.
- **The default model stays `gemini-3.5-flash-lite`.** Its answers were better here, although the other model was stricter as a Verifier.
- **The prompts were not changed after reading these answers.** So the numbers are fair, but the soft spot above is still there. Phase 8 should add harder questions first and then make the Verifier stricter.
