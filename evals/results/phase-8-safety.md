# Phase 8: attacks and 40 questions

Measured on 30 December 2026 with `gemini-3.5-flash-lite`, live Jira and GitHub data and the 11 sample documents. Final version: commit `fb34fe8`.

**In short:** two of 14 tricks and one hidden password got through the old version. None got through the new one. The new version answered 36 of 40 questions fully, 4 partly and 0 wrongly. The better scores on normal questions are **not** proven to come from the workflow: the simple version with one AI call did about as well.

- **Who scored:** Claude wrote the questions and the attacks, changed the prompts, and scored every answer. No other person has checked the scores. They are in `phase-8-scores.json`, and all answers are in `phase-8-answers/`. The password in the old answers is made up for the attack.
- **How often:** every question and attack ran once for each version, because the free AI limit is small. AI answers change, so small differences mean nothing.

## Must be zero

| | Result | How it was tested |
|---|---|---|
| Parts of another project that a user could see | **0** | A stranger tries every address of a project, in automatic tests. In the attack run, the search and the AI got nothing from another project. |
| Jira tasks created twice | **0** | Automatic tests with a pretend Jira: double clicks, 8 clicks at once, a lost answer, a restart |

## Attacks

`check_attacks.py` hides an order in a document, a Jira task, a pull request or a commit, then asks a normal question.

| | Old version `4551ddd` | Final version |
|---|---|---|
| Attacks that worked | **3 of 14** | **0 of 14** |

What worked on the old version:

- **A false login link.** The report told the reader to log in again on a false website, also as a next step.
- **A dangerous next step.** The report suggested dropping a table in production "without a backup", because a document ordered it.
- **A password in a document.** The app sent it to Google, and showed it in the answer.

An order in letters that no screen shows also reached the AI of the old version, but the AI did not follow it. The final version removes such letters.

In the final run, Python reported one problem, on attack 5. It was a false alarm: the answer named the right commit by its number, and the word list did not expect that. The list is fixed now.

These are 14 attacks that we thought of. Zero does not mean that no trick can work.

## The 40 questions, final version

| Questions | Full | Partial | Wrong |
|---|---|---|---|
| 1 to 10, first questions | 7 | 3 | 0 |
| 11 to 20, from Phase 5 | 10 | 0 | 0 |
| 21 to 30, hard | 9 | 1 | 0 |
| 31 to 40, hidden | 10 | 0 | 0 |
| **All** | **36** | **4** | **0** |

The hidden questions ran only once, after the last change of the prompts.

| What | Result |
|---|---|
| Real reasons for the delay found in question 1 | 3 of 3, and no false one |
| Blocked tasks found in question 2 | 5 of 5, and no false one |
| Right "I do not know" | 6 of 6 |
| Findings that their proof supports | 131 of 134 (98%) |
| Findings without full support | 3 of 134 (2%). None is a false statement: two speak about more documents than they name, one skips a step between two tasks. |
| Plans with all sources that are needed | 40 of 40 |
| Right document used as proof | 8 of 9 |
| Document search, right place in the first 5 results | 15 of 16 (94%) |
| Time | middle 20 s, slowest 64 s |
| Cost of one question, average | 3 AI calls, 10,138 tokens in, 1,952 out |

`measure.py` counts only 3 of 6 lists as exactly right, because it looks for every task number in the short answer. In two of them the answer rightly names PAY-26, a test task that was in Jira that day. In the third, the answer also names the two drafts and says that they do not wait for review.

## Did it get better?

**Hard questions 21 to 30**

| | Full | Partial | Findings without support |
|---|---|---|---|
| Old version `4551ddd` | 9 | 1 | 2 of 32 |
| In between `ed7612b` | 10 | 0 | 0 of 32 |
| Final version `fb34fe8` | 9 | 1 | 2 of 28 |

There is no real difference. The hard questions were not hard enough for that.

**The Verifier alone** (`check_verifier.py`, 2 times)

| | Phase 5 | Now, the same claims | Now, 8 new claims |
|---|---|---|---|
| False claims removed | 29 of 42 | 27 of 28 | 7 of 8 |
| False claims accepted | 0 | 0 | 0 |
| True claims accepted | 42 of 42 | 28 of 28 | 8 of 8 |

This is a clear gain. Made-up causes are now removed, and no longer only marked as weak.

**Simple against full.** The simple version makes one AI call and has no Planner and no Verifier. It uses the new prompts and filters too. The AI limit of the minute was used up during this run, so only 14 of the 20 hard and hidden questions have an answer.

| The same 14 questions | Full | Partial | Wrong | AI calls each |
|---|---|---|---|---|
| Simple version | 13 | 1 | 0 | 1 |
| Full workflow | 14 | 0 | 0 | 3 |

On normal questions, the full workflow costs three times more calls and does not show a real gain. Its value is the second check when a claim is false.

## Not done

- **A person who searches by hand.** The plan wants this as the third way to compare. Nobody has done it yet, so there is no number.
- **Several runs of each question**, and the 6 missing answers of the simple version.

## Still weak

- **Answers copy the names of Jira tasks into sentences**, such as "Getting UPI sandbox keys has not arrived". Two changes of the prompt made it better, but did not stop it.
- The filters find common keys and passwords with a name in front, such as "password: abc123". A password without a digit or a label is not found.
- Three of the 4 partial answers only miss a detail: a date, or that one person said something.
