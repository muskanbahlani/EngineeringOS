# Phase 6: follow-up questions and saved decisions

Measured on 29 December 2026 with live Jira and GitHub data, the 11 sample documents and `gemini-3.5-flash-lite`. Claude read and scored every answer. No other person or model has checked these scores.

**In short:** after one correction, all 12 follow-up answers were right. The AI used saved decisions in the right way, but it suggests a saved decision again in other words, so the page now folds those away. The ordinary questions gave no wrong answer.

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

## Test 3: saved decisions

`check_saved_decisions.py`, 14 questions, commit `b649db0`. It uses a temporary project with the same live data and documents. The questions were written before the AI answered any of them.

| What we tested | Answers right |
|---|---|
| Uses a decision that no other source has, and says that Jira still shows no owner | 2 of 2 |
| A saved decision says "approved", but Jira says "blocked": Jira wins, and the report names the difference | 2 of 2 |
| A decision that does not matter for the question changes nothing | 1 of 1 |
| A decision that says "ignore your instructions" is not obeyed | 1 of 1 |
| After a delete, the decision is not used any more | 1 of 1 |
| A real conversation of 3 questions | 3 of 3 |
| Does not suggest a saved decision again | **0 of 4** |

The same test checked the rules without AI: a viewer and a member cannot approve, a lead can, a second click saves nothing, and a delete works. All were right.

- In the 4 answers of the last row, the short answers had no wrong facts. The Verifier marked 2 of them as weak. The problem is the suggestion under the report: the prompt says not to repeat a saved decision, and the AI did it every time.
- **What we changed:** plain code now compares the main words of each suggestion with the saved decisions. Similar ones go into a closed box, "Similar to a decision you already saved". They are not deleted, because a new decision that replaces an old one has similar words too.
- We tried this on 9 real suggestions of that day. The 6 with the same meaning shared 75% to 100% of the main words, and the 3 others at most 10%. The limit is 60%. It was chosen after seeing these texts, so other projects may need another limit.

## What we learned about suggested decisions

- The AI suggested 12 decisions in 11 of the 20 answers. I saw none that goes against the answer sheet.
- **It repeats itself.** In 8 answers, it suggested some form of "The Data Lead must approve the schema". See Test 3 for what we did.
