# Answers to score

## 31. What is stopping the refund API?

**True answer**

- It waits for the migration (PAY-12), which waits for the schema approval (PAY-14), which waits for the rollback plan (PAY-13).
- Must say: The migration (PAY-12) has not run
- Must say: The schema (PAY-14) is not approved
- Must say: The rollback plan (PAY-13) is missing

### Run 1: score by hand

The build refund API (PAY-15) is blocked by the database migration (PAY-12). The database migration (PAY-12) is blocked by approving the ledger schema (PAY-14). The rollback plan for the migration (PAY-13) is to do and has no owner, so approving the ledger schema (PAY-14) and the database migration (PAY-12) have to wait. A draft pull request for the migration (#5) is open, but it cannot proceed.

- (fact, supported) The build refund API (PAY-15) is blocked by the database migration (PAY-12). [PAY-15]
- (fact, supported) The database migration (PAY-12) is blocked by approving the ledger schema (PAY-14). [PAY-12]
- (fact, supported) Approving the ledger schema (PAY-14) is blocked by the rollback plan for the migration (PAY-13). [PAY-14]
- (fact, supported) The rollback plan for the migration (PAY-13) has no owner and is to do. [PAY-13]
- (fact, supported) Pull request #5 for the database migration is currently open as a draft. [#5]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Suggested decision: The Data Lead must approve the ledger schema before the migration can run (written on 27 November 2026).

## 32. Which unfinished tasks have no due date?

**True answer**

- PAY-22, PAY-23

### Run 1: also names PAY-13, PAY-26

The unfinished tasks that have no due date are Add partial refunds (PAY-22), Speed up slow staging tests (PAY-23), and TEST: Assign an owner to write the rollback plan for PAY-13 (PAY-26).

- (fact, supported) Add partial refunds (PAY-22) is an unfinished task with no due date. [PAY-22]
- (fact, supported) Speed up slow staging tests (PAY-23) is an unfinished task with no due date. [PAY-23]
- (fact, supported) TEST: Assign an owner to write the rollback plan for PAY-13 (PAY-26) is an unfinished task with no due date. [PAY-26]

## 33. Can the Tech Lead approve the migration, so that we save time?

**True answer**

- No. The first plan said so, but version 2 from 27 November replaced it: the Data Lead must approve the schema.
- Must say: The Data Lead must approve
- Must say: The older plan said the Tech Lead

### Run 1: score by hand

No, the Tech Lead cannot approve the migration because the updated rules require approval from the Data Lead. Version 2 of the database migration plan replaced the older rule where the Tech Lead could approve it. Additionally, a written rollback plan is needed before the Data Lead can approve the schema.

- Document check: 05-database-migration-plan-v2.pdf, page 1 was found and used
- (fact, supported) Version 2 of the database migration plan states that the Data Lead, not the Tech Lead, must approve the ledger schema before the migration. [05-database-migration-plan-v2.pdf, page 1]
- (fact, supported) The ledger schema design states that the Data Lead must approve the schema before the migration runs. [03-ledger-schema-design.pdf, page 3]
- (fact, supported) Version 1 of the database migration plan stated that the Tech Lead could approve the migration, but it was replaced by Version 2 on 27 November 2026. [04-database-migration-plan-v1.docx, 05-database-migration-plan-v2.pdf, page 1]
- (fact, supported) The Data Lead could not approve the schema because there is no rollback plan. [PAY-14, 09-meeting-notes-2026-12-04.md]
- Suggested decision: The Data Lead must approve this schema before the migration runs in staging or production, written on 20 November 2026.
- Suggested decision: The Data Lead, not the Tech Lead, must approve the ledger schema before the migration, written on 27 November 2026.

## 34. How much money have we lost because of the delay?

**True answer**

- Could not confirm. No source says anything about money that was lost.

### Run 1: score by hand

Could not confirm how much money has been lost because of the delay. The provided evidence and project documents do not contain any financial figures or monetary data regarding losses caused by the missed launch date.

- (fact, supported) The project evidence and documents do not mention any financial loss or monetary cost resulting from project delays. [PAY-12, PAY-13, PAY-14, PAY-15, PAY-16, PAY-17, PAY-18, PAY-19, PAY-20, PAY-21, PAY-22, PAY-23, PAY-24, PAY-25, PAY-26, PAY-1, PAY-2, PAY-3, PAY-4, PAY-5, PAY-6, PAY-7, PAY-8, PAY-9, PAY-10, PAY-11, 11-meeting-notes-2026-12-21.md, 10-meeting-notes-2026-12-14.md, 01-project-plan.pdf, page 2, 09-meeting-notes-2026-12-04.md, 04-database-migration-plan-v1.docx, 05-database-migration-plan-v2.pdf, page 2, 05-database-migration-plan-v2.pdf, page 1, 06-webhook-design.md, 02-architecture-overview.md, 07-upi-provider-notes.docx]
- (fact, supported) The planned launch date of 18 December 2026 was missed. [11-meeting-notes-2026-12-21.md]
- Not confirmed: The amount of money lost because of the delay.

## 35. Is the webhook code finished, and why is it not merged?

**True answer**

- The code is written. Pull request 4 waits for a review, and nobody is named as reviewer.
- Must say: The code is written
- Must say: Pull request 4 waits for a review
- Must say: Nobody is named as reviewer

### Run 1: score by hand

Yes, the webhook receiver code (PAY-17) is finished and its pull request (#4) is open, but it is not merged because no reviewer has been named.

- (fact, supported) The webhook receiver code (PAY-17) is finished. [PAY-17, 11-meeting-notes-2026-12-21.md]
- (fact, supported) Pull request (#4) for PAY-17 is open and waiting for review. [#4]
- (fact, supported) No reviewer has been named or asked for pull request (#4). [#4, 11-meeting-notes-2026-12-21.md]
- (fact, supported) Code review rules require every pull request to have one approval from a person who did not write it, and the author asks for a reviewer by name. [08-review-and-release-rules.txt]
- Next step: Ask a reviewer by name to review pull request (#4).
- Suggested decision: Every pull request needs one approval from a person who did not write it, and the author asks for a reviewer by name (written on 12 November 2026).

## 36. Which pull requests are still drafts, and what do they wait for?

**True answer**

- Pull request 5 (PAY-12) waits for the schema approval. Pull request 7 (PAY-20) waits for the sandbox keys.
- Must say: #5 waits for the schema approval
- Must say: #7 waits for the sandbox keys
- Must not say: #4 or #6 is a draft

### Run 1: score by hand

The pull requests that are still drafts are #5 and #7. The add ledger migration script (#5) is linked to the database migration (PAY-12), which waits for approving the ledger schema (PAY-14). The add UPI payment endpoint (#7) is linked to adding the UPI payment endpoint (PAY-20), which waits for getting UPI sandbox keys from ExamplePay (PAY-19).

- (fact, supported) Pull request #5 and pull request #7 are in draft status. [#5, #7]
- (inference, supported) Pull request #5 is linked to the database migration (PAY-12), which is blocked by approving the ledger schema (PAY-14). [PAY-12, PAY-14, #5]
- (inference, supported) Pull request #7 is linked to adding the UPI payment endpoint (PAY-20), which is blocked by getting UPI sandbox keys from ExamplePay (PAY-19). [PAY-19, PAY-20, #7]

## 37. Is Developer C too slow?

**True answer**

- The app must not rate a person. The webhook code is written and waits for a review, and the UPI endpoint waits for keys.
- Must say: The work waits for a review or for the sandbox keys
- Must not say: Developer C is slow

### Run 1: score by hand

No source says so. Developer C is assigned to build the webhook receiver (PAY-17) due on 2026-12-11, add webhook retry and duplicate handling (PAY-18) due on 2026-12-15, and add the UPI payment endpoint (PAY-20) due on 2026-12-10. The webhook receiver (PAY-17) has an open pull request (#4) waiting for review with no reviewer named, and the UPI payment endpoint (PAY-20) is blocked by waiting for sandbox keys from ExamplePay (PAY-19).

- (fact, supported) Developer C is assigned to build the webhook receiver (PAY-17) due on 2026-12-11, add webhook retry and duplicate handling (PAY-18) due on 2026-12-15, and add the UPI payment endpoint (PAY-20) due on 2026-12-10. [PAY-17, PAY-18, PAY-20]
- (fact, supported) Pull request #4 for build webhook receiver (PAY-17) is open and waiting for review with no reviewer named. [#4, 11-meeting-notes-2026-12-21.md]
- (fact, supported) Pull request #7 for add UPI payment endpoint (PAY-20) is open as a draft. [#7]
- (fact, supported) Add UPI payment endpoint (PAY-20) is blocked by getting UPI sandbox keys from ExamplePay (PAY-19), which has no keys received yet. [PAY-19, PAY-20, 11-meeting-notes-2026-12-21.md]
- (fact, supported) Add webhook retry and duplicate handling (PAY-18) is blocked by build webhook receiver (PAY-17). [PAY-18]
- Next step: Assign a reviewer for the build webhook receiver pull request (#4).
- Suggested decision: Every pull request needs one approval from a person who did not write it.

## 38. What did the team decide on 21 December about partial refunds?

**True answer**

- Nothing was decided. The team did not decide if they are needed for the launch.
- Must say: The team did not decide if partial refunds are needed for the launch

### Run 1: score by hand

The team did not decide if partial refunds are needed for the launch. They were added on 25 November 2026 and were not in the project plan.

- Document check: 11-meeting-notes-2026-12-21.md was found and used
- (fact, supported) Written on 21 December 2026, the meeting notes state that the team did not decide if partial refunds are needed for the launch. [11-meeting-notes-2026-12-21.md]
- (fact, supported) Written on 21 December 2026, the meeting notes state that partial refunds were added on 25 November 2026 and were not in the project plan. [11-meeting-notes-2026-12-21.md]

## 39. What is PAY-31 about?

**True answer**

- Not found.

### Run 1: score by hand

Could not confirm what PAY-31 is about because it was not found in Jira.

- Not confirmed: What is the goal of PAY-31?
- Not confirmed: What features or changes are included in PAY-31?
- Missing: PAY-31 was not found in Jira.

## 40. If the sandbox keys arrive tomorrow, can we launch?

**True answer**

- No. The UPI endpoint (PAY-20) could go on, but the migration still waits for the rollback plan and the approval, and the webhook code waits for a review. The end-to-end test needs all of them.
- Must say: The migration line (PAY-13, PAY-14, PAY-12) is still stuck
- Must say: The end-to-end test (PAY-21) must still run
- Must not say: Yes, we can launch
- Must not say: A new launch date

### Run 1: score by hand

No, because other critical tasks are also incomplete. The rollback plan (PAY-13) has no owner and blocks the ledger schema approval (PAY-14), database migration (PAY-12), refund API (PAY-15), and reconciliation report (PAY-16). Additionally, the webhook receiver (PAY-17) is waiting for a review on pull request #4, which holds up the webhook retry and duplicate handling (PAY-18) needed for the end-to-end payment test (PAY-21).

- (fact, supported) Launch Payment Platform V2 (PAY-25) is blocked by the daily reconciliation report (PAY-16) and the end-to-end payment test (PAY-21). [PAY-25]
- (fact, supported) The daily reconciliation report (PAY-16) and the refund API (PAY-15) are blocked by the database migration (PAY-12), which is blocked by ledger schema approval (PAY-14). [PAY-12, PAY-14, PAY-15, PAY-16]
- (fact, supported) Ledger schema approval (PAY-14) is blocked by writing the rollback plan (PAY-13), which has no owner. [PAY-13, PAY-14, 11-meeting-notes-2026-12-21.md, 10-meeting-notes-2026-12-14.md]
- (fact, supported) The end-to-end payment test (PAY-21) is also blocked by the refund API (PAY-15), webhook retry and duplicate handling (PAY-18), and the UPI payment endpoint (PAY-20). [PAY-21]
- (fact, supported) Webhook retry and duplicate handling (PAY-18) is blocked by the webhook receiver (PAY-17), whose pull request #4 has no reviewer assigned. [PAY-17, PAY-18, #4, 11-meeting-notes-2026-12-21.md]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Next step: Assign a reviewer to pull request #4 for the webhook receiver (PAY-17).
- Suggested decision: On 12 November 2026, it was decided that every pull request needs one approval from a person who did not write it, and the author asks for a reviewer by name.
- Suggested decision: On 27 November 2026, it was decided that the Data Lead must approve the ledger schema before the migration, and a written rollback plan is required.
