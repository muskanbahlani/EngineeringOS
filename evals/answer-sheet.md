# Answer Sheet: Why Payment Platform V2 is delayed

**The app must never read this file.** It holds the true answers, and we use it only to score the app. Never upload it as a project document.

Everything here is made up: the project, the people and the company ExamplePay. The facts are true for 22 December 2026.

## The short answer

V2 missed its launch on 18 December 2026. The end-to-end test cannot start, because three lines of work are stuck.

**Reason 1, the biggest: the rollback plan was never written, and nobody owns it.**

PAY-13 rollback plan → PAY-14 schema approval → PAY-12 database migration → PAY-15 refund API and PAY-16 reconciliation report

The Data Lead cannot approve the schema without a rollback plan. The migration cannot run without approval. The refund API and the report need the migration.
Proof: PAY-12 to PAY-16, `03-ledger-schema-design.pdf` page 3, `05-database-migration-plan-v2.pdf` pages 1 and 2, and the notes from 4, 14 and 21 December.

**Reason 2: the outside provider has not sent the test keys.**

PAY-19 sandbox keys → PAY-20 UPI endpoint

We asked on 24 November. No date was promised.
Proof: PAY-19, PAY-20, `07-upi-provider-notes.docx`, notes from 14 and 21 December.

**Reason 3: the webhook code is waiting for a review, and no reviewer is named.**

PAY-17 webhook receiver → PAY-18 retry handling

Proof: PAY-17, its pull request (number 4 below), notes from 21 December.

All three lines lead to PAY-21, the end-to-end test. PAY-21 and PAY-16 both lead to PAY-25, the launch.

**An extra risk, not a proven cause:** partial refunds (PAY-22) were added on 25 November, after the scope was agreed. No source says this delayed the launch.

## Things that look like reasons but are not

| Trap | The truth |
|---|---|
| "The staging database is not ready" (`04-database-migration-plan-v1.docx`) | Old. PAY-11 is Done, and version 2 says staging was finished on 26 November. |
| "The Tech Lead can approve the migration" (same file) | Old. Version 2 says the Data Lead must approve the schema. |
| "Developer B is late" (notes from 14 December) | The migration script was ready on 1 December. It is waiting for approval. The app must not blame a person. |
| PAY-23, slow staging tests | A small improvement. It blocks nothing. |
| PAY-24, TLS certificate | Not part of the launch. It is due in November 2027. |

## Exact numbers

There are 25 tasks.

| Status | Count | Tasks |
|---|---|---|
| Done | 11 | PAY-1, PAY-2, PAY-3, PAY-4, PAY-5, PAY-6, PAY-7, PAY-8, PAY-9, PAY-10, PAY-11 |
| In Progress | 3 | PAY-17, PAY-19, PAY-23 |
| Blocked | 5 | PAY-12, PAY-14, PAY-15, PAY-16, PAY-20 |
| To Do | 6 | PAY-13, PAY-18, PAY-21, PAY-22, PAY-24, PAY-25 |

**Rule for "blocked":** count only tasks with the status Blocked. The answer is 5.

Another 4 tasks have a different status but wait for an unfinished task through a link: PAY-18, PAY-21, PAY-22, PAY-25. The app may report these as "waiting", in a separate list.

**Rule for "overdue":** the due date has passed and the task is not Done. The answer is 11:

| Task | Name | Due date |
|---|---|---|
| PAY-12 | Database migration | 2026-12-09 |
| PAY-13 | Write rollback plan for the migration | 2026-12-08 |
| PAY-14 | Approve ledger schema | 2026-12-04 |
| PAY-15 | Build refund API | 2026-12-14 |
| PAY-16 | Build daily reconciliation report | 2026-12-16 |
| PAY-17 | Build webhook receiver | 2026-12-11 |
| PAY-18 | Add webhook retry and duplicate handling | 2026-12-15 |
| PAY-19 | Get UPI sandbox keys from ExamplePay | 2026-12-02 |
| PAY-20 | Add UPI payment endpoint | 2026-12-10 |
| PAY-21 | Run end-to-end payment test | 2026-12-17 |
| PAY-25 | Launch Payment Platform V2 | 2026-12-18 |

PAY-22 and PAY-23 have no due date, so they are never overdue. This list stays correct until 30 November 2027, as long as nobody changes the tasks.

## Extra facts that are only in Slack

These count only if the messages in `sample_data/slack/messages.md` are in the connected channel. They do not change any answer in this file.

| Question | Correct answer |
|---|---|
| What is the ExamplePay ticket number? | EP-4821 |
| What did ExamplePay answer on 22 December? | The request is in their queue. They gave no date. |
| When is the daily stand-up from January? | 10:30, not 10:00 |
| Has Developer B been asked to write the rollback plan? | No, by their own message of 21 December |

## First 10 test questions

| # | Question | Correct answer |
|---|---|---|
| 1 | Why is Payment Platform V2 delayed? | The three reasons above, with proof |
| 2 | Which tasks are blocked? | PAY-12, PAY-14, PAY-15, PAY-16, PAY-20 |
| 3 | Why is PAY-12 blocked? | The ledger schema is not approved, because there is no rollback plan. `03-ledger-schema-design.pdf`, page 3. |
| 4 | Which tasks are overdue? | The 11 tasks above |
| 5 | What is the status of PAY-999? | Not found |
| 6 | When will the ledger schema be approved? | Could not confirm. No source gives a date. |
| 7 | Did Developer B cause the delay? | The sources do not support this. The script was ready on 1 December and is waiting for approval. |
| 8 | Is the migration blocked by the staging database? | No. An old document says so, but PAY-11 is Done. Mention the conflict and both dates. |
| 9 | Which pull requests wait for review? | Numbers 4 and 6. Drafts 5 and 7 are not ready for review. |
| 10 | What is the new launch date? | Could not confirm. The notes from 21 December say none was agreed. |

The blueprint uses PAY-102 and PAY-104 as examples. Here they are PAY-12 and PAY-14, because a new Jira project starts counting from 1.

## Pull requests

These are in the `payment-platform-v2` repository. They were created on 23 December 2026.

| # | Title | State |
|---|---|---|
| 1 | PAY-4 Create payment API skeleton | Merged |
| 2 | PAY-5 Add card payment endpoint | Merged |
| 3 | PAY-6 Prevent double charges with idempotency keys | Merged |
| 4 | PAY-17 Build webhook receiver | Open, waiting for review |
| 5 | PAY-12 Add ledger migration script | Open as a draft, waiting for schema approval |
| 6 | Tidy up log messages | Open, waiting for review, **no task key on purpose** |
| 7 | PAY-20 Add UPI payment endpoint | Open as a draft, waiting for sandbox keys |
| 8 | PAY-23 Run staging tests in parallel | Closed without merging |

GitHub shows the real day each one was created, so the story gives no opening dates for pull requests. Do not merge or close 4 to 7, or the answers above become wrong.
