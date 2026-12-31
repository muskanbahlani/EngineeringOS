# Slack: results with the real AI

30 December 2026 (UTC). Model: gemini-3.5-flash-lite. Jira and GitHub were live, Slack was pretend with the messages of `sample_data/slack/messages.md`, and no documents were loaded. Claude scored the answers, and akshat has not checked them yet. Run it again with `python evals/check_slack.py`.

| Question | First version | After the fix |
|---|---|---|
| What is the ExamplePay ticket number? | Wrong | Right, marked "Weak proof" |
| What did ExamplePay answer on 22 December? | Right | Right, marked "Weak proof" |
| When is the daily stand-up from January? | No answer (AI limit) | Right, marked "Weak proof" |
| Has Developer B been asked to write the rollback plan? | Right | Right |
| Why is Payment Platform V2 delayed? | No answer (AI limit) | Right, all 3 causes |

**What went wrong first:** the Planner could choose if Slack was needed. For the ticket number it chose only documents, so the AI answered with two Jira task numbers, and the Verifier accepted that. Now the app always reads Slack when it is connected.

**Limits of this test:** one run of 5 questions, with 4 short conversations. It does not show how well this works in a busy channel.
