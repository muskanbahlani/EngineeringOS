# Phase 6: follow-up questions and saved decisions

Measured on 29 December 2026 with live Jira and GitHub data, the 11 sample documents and `gemini-3.5-flash-lite`. Claude read and scored every answer. No other person or model has checked these scores.

**In short:** after one correction, all 12 follow-up answers were right. The ordinary questions gave no wrong answer.

## Test 1: follow-up questions

`check_follow_ups.py`, 2 runs of each question. The test changes a copy of the old data, so we know what is different today. Nothing is changed in Jira.

| | First try, 5 questions (commit `7a1d6f3`) | After the correction, 6 questions (commit `a7bb34a`) |
|---|---|---|
| Python found the right changes | 10 of 10 | 12 of 12 |
| Answer right | 7 | 12 |
| Answer partly right | 3 | 0 |
| Answer wrong | 0 | 0 |

- **What went wrong first:** "Has that blocker changed?" got "No, it is still blocked", and then the change. The facts were right, but the "No" misleads. This happened in 2 of 2 runs. The third partly right answer named 2 extra tasks in a list of blocked tasks.
- **What we changed:** the prompts now say to start with "Yes" if anything changed, also if the work is still blocked.
- **How fair is this?** Questions 31 to 35 were known when the prompts were corrected. Only question 36 is new, so 2 of the 12 answers test new words. In question 34, we also corrected a mistake in our own earlier answer.

## Test 2: the 20 older questions

`run_questions.py`, 1 run of each question, commit `7a1d6f3`. The correction after it changed only the prompts for follow-ups. This test looks for damage, because the Analyst can now also suggest decisions.

| Fully right | Partly right | Wrong | No answer |
|---|---|---|---|
| 16 of 20 | 4 of 20 | 0 | 0 |

- The 4 partly right answers left something out: some of the held-up tasks (question 1), a date (questions 7 and 13), and that two documents disagree (question 8). The answers of the last check before Phase 6 had the same kind of gaps: 37 of 46 were fully right.
- One run of each question is too little to see a small change.

## What we learned about suggested decisions

- The AI suggested 12 decisions in 11 of the 20 answers. I saw none that goes against the answer sheet.
- **It repeats itself.** In 8 answers, it suggested some form of "The Data Lead must approve the schema". The app stops the same words from being saved twice, but not the same meaning in other words.
- **Not tested with the real AI:** answers that use a saved decision. Automatic tests check that a saved decision reaches the AI and leaves again after a delete.
