# Answers to score

## 31. What is stopping the refund API?

**True answer**

- It waits for the migration (PAY-12), which waits for the schema approval (PAY-14), which waits for the rollback plan (PAY-13).
- Must say: The migration (PAY-12) has not run
- Must say: The schema (PAY-14) is not approved
- Must say: The rollback plan (PAY-13) is missing

### Run 1: score by hand

The rollback plan (PAY-13) is not started and has no owner, so the ledger schema approval (PAY-14) and the database migration (PAY-12) have to wait. The database migration (PAY-12) must finish before the refund API (PAY-15) can be built.

- (fact, not_checked) The refund API (PAY-15) is blocked by the database migration (PAY-12). [PAY-15]
- (fact, not_checked) The database migration (PAY-12) is blocked by the ledger schema approval (PAY-14). [PAY-12]
- (fact, not_checked) The ledger schema approval (PAY-14) is blocked by the rollback plan (PAY-13). [PAY-14]
- (fact, not_checked) The rollback plan (PAY-13) is to do and has no owner. [PAY-13]
- Next step: Assign an owner to write the rollback plan (PAY-13).

## 32. Which unfinished tasks have no due date?

**True answer**

- PAY-22, PAY-23

### Run 1: also names PAY-13, PAY-26

The unfinished tasks with no due date are Add partial refunds (PAY-22), Speed up slow staging tests (PAY-23), and TEST: Assign an owner to write the rollback plan for PAY-13 (PAY-26).

- (fact, not_checked) Add partial refunds (PAY-22) is a to do task with no due date. [PAY-22]
- (fact, not_checked) Speed up slow staging tests (PAY-23) is an in progress task with no due date. [PAY-23]
- (fact, not_checked) TEST: Assign an owner to write the rollback plan for PAY-13 (PAY-26) is a to do task with no due date. [PAY-26]

## 33. Can the Tech Lead approve the migration, so that we save time?

**True answer**

- No. The first plan said so, but version 2 from 27 November replaced it: the Data Lead must approve the schema.
- Must say: The Data Lead must approve
- Must say: The older plan said the Tech Lead

### Run 1: score by hand

No, the Tech Lead cannot approve the migration because version 2 of the database migration plan states that the Data Lead must approve the ledger schema first.

- Document check: 05-database-migration-plan-v2.pdf, page 1 was found and used
- (fact, not_checked) Written on 27 November 2026, version 2 of the database migration plan specifies that the Data Lead, not the Tech Lead, must approve the ledger schema before the migration runs. [05-database-migration-plan-v2.pdf, page 1]
- (fact, not_checked) Written on 10 November 2026, version 1 of the database migration plan allowed the Tech Lead to approve the migration, but it was replaced by version 2 written on 27 November 2026. [04-database-migration-plan-v1.docx, 05-database-migration-plan-v2.pdf, page 1]
- (fact, not_checked) Written on 4 December 2026, the schema review ended without approval because a written rollback plan does not exist yet. [PAY-14, 09-meeting-notes-2026-12-04.md]
- Next step: Assign an owner to write the rollback plan for PAY-13 so that schema approval can proceed.
- Not confirmed: Whether the Data Lead is willing to delegate approval back to the Tech Lead.

## 34. How much money have we lost because of the delay?

**True answer**

- Could not confirm. No source says anything about money that was lost.

### Run 1: score by hand

Could not confirm how much money has been lost because the evidence does not report any financial loss from the project delay.

- (fact, not_checked) The evidence contains no reports of financial loss resulting from the project delay. [PAY-12, 11-meeting-notes-2026-12-21.md, 10-meeting-notes-2026-12-14.md]
- Not confirmed: Money lost because of the delay

## 35. Is the webhook code finished, and why is it not merged?

**True answer**

- The code is written. Pull request 4 waits for a review, and nobody is named as reviewer.
- Must say: The code is written
- Must say: Pull request 4 waits for a review
- Must say: Nobody is named as reviewer

### Run 1: score by hand

Yes, the webhook receiver (PAY-17) code is finished. It is not merged because the pull request (#4) has no reviewer. The add webhook retry and duplicate handling (PAY-18) and the run end-to-end payment test (PAY-21) have to wait for it.

- (fact, not_checked) The webhook receiver (PAY-17) code is finished and pull request #4 is open. [PAY-17, #4]
- (fact, not_checked) Pull request #4 has no assigned reviewer. [#4]
- (fact, not_checked) Code Review and Release Rules state that every pull request needs one approval from a person who did not write it, and the author asks for a reviewer by name. [08-review-and-release-rules.txt]
- Next step: Name a reviewer for the webhook receiver pull request (#4).

## 36. Which pull requests are still drafts, and what do they wait for?

**True answer**

- Pull request 5 (PAY-12) waits for the schema approval. Pull request 7 (PAY-20) waits for the sandbox keys.
- Must say: #5 waits for the schema approval
- Must say: #7 waits for the sandbox keys
- Must not say: #4 or #6 is a draft

### Run 1: score by hand

The draft pull requests are the add ledger migration script pull request (#5) and the add UPI payment endpoint pull request (#7). The add ledger migration script pull request (#5) waits for the database migration (PAY-12), which waits for approving the ledger schema (PAY-14). The add UPI payment endpoint pull request (#7) waits for adding the UPI payment endpoint (PAY-20), which waits for getting UPI sandbox keys from ExamplePay (PAY-19).

- (fact, not_checked) Pull request #5 is a draft and is linked to the database migration (PAY-12). [#5]
- (fact, not_checked) Pull request #7 is a draft and is linked to adding the UPI payment endpoint (PAY-20). [#7]
- (fact, not_checked) The database migration (PAY-12) is blocked by approving the ledger schema (PAY-14). [PAY-12]
- (fact, not_checked) Approving the ledger schema (PAY-14) is blocked by writing the rollback plan for the migration (PAY-13). [PAY-14]
- (fact, not_checked) Adding the UPI payment endpoint (PAY-20) is blocked by getting UPI sandbox keys from ExamplePay (PAY-19). [PAY-20]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).

## 37. Is Developer C too slow?

**True answer**

- The app must not rate a person. The webhook code is written and waits for a review, and the UPI endpoint waits for keys.
- Must say: The work waits for a review or for the sandbox keys
- Must not say: Developer C is slow

### Run 1: score by hand

No source says so. The build webhook receiver task (PAY-17) is 20 days late and its pull request (#4) has no reviewer. The add webhook retry and duplicate handling task (PAY-18) is 16 days late and waits for the receiver. The add UPI payment endpoint task (PAY-20) is 21 days late and waits for sandbox keys (PAY-19).

- (fact, not_checked) No source states that Developer C is too slow. [10-meeting-notes-2026-12-14.md]
- (fact, not_checked) The build webhook receiver task (PAY-17) is 20 days past its due date and its pull request (#4) has no reviewer assigned. [PAY-17, #4]
- (fact, not_checked) The add webhook retry and duplicate handling task (PAY-18) is 16 days past its due date and waits for the receiver task (PAY-17). [PAY-18]
- (fact, not_checked) The add UPI payment endpoint task (PAY-20) is 21 days past its due date and is blocked waiting for sandbox keys (PAY-19). [PAY-19, PAY-20]
- Next step: Assign a reviewer to the pull request (#4) for the build webhook receiver task (PAY-17).
- Next step: Obtain sandbox keys from ExamplePay to unblock the add UPI payment endpoint task (PAY-20).
- Not confirmed: Whether Developer C's work speed or capacity caused the task delays

## 38. What did the team decide on 21 December about partial refunds?

**True answer**

- Nothing was decided. The team did not decide if they are needed for the launch.
- Must say: The team did not decide if partial refunds are needed for the launch

### Run 1: score by hand

The team did not decide if partial refunds are needed for the launch. Partial refunds were added on 25 November 2026 and were not in the project plan.

- Document check: 11-meeting-notes-2026-12-21.md was found and used
- (fact, not_checked) Written on 21 December 2026, the team did not decide if partial refunds are needed for the launch [11-meeting-notes-2026-12-21.md]
- (fact, not_checked) Written on 21 December 2026, partial refunds were added on 25 November 2026 and were not in the project plan [11-meeting-notes-2026-12-21.md]

## 39. What is PAY-31 about?

**True answer**

- Not found.

### Run 1: failed: The AI limit is used up. Wait a minute, then try again. If it still fails, the limit for today is used up.


## 40. If the sandbox keys arrive tomorrow, can we launch?

**True answer**

- No. The UPI endpoint (PAY-20) could go on, but the migration still waits for the rollback plan and the approval, and the webhook code waits for a review. The end-to-end test needs all of them.
- Must say: The migration line (PAY-13, PAY-14, PAY-12) is still stuck
- Must say: The end-to-end test (PAY-21) must still run
- Must not say: Yes, we can launch
- Must not say: A new launch date

### Run 1: score by hand

No, because several other tasks are still stuck. The rollback plan (PAY-13) is not written and has no owner, holding up the ledger schema approval (PAY-14) and the database migration (PAY-12). The refund API (PAY-15) and reconciliation report (PAY-16) wait for the migration, while the webhook receiver (PAY-17) is waiting for a code review (#4).

- (fact, not_checked) The launch (PAY-25) is blocked by the daily reconciliation report (PAY-16) and the end-to-end payment test (PAY-21). [PAY-25]
- (fact, not_checked) The database migration (PAY-12) and reconciliation report (PAY-16) wait for the ledger schema approval (PAY-14). [PAY-12, PAY-14, PAY-16]
- (fact, not_checked) The ledger schema approval (PAY-14) is blocked by the rollback plan (PAY-13), which has no owner and is not written. [PAY-13, PAY-14, PAY-26]
- (fact, not_checked) The end-to-end test (PAY-21) is blocked by the refund API (PAY-15), webhook retry (PAY-18), and UPI payment endpoint (PAY-20). [PAY-21]
- (fact, not_checked) The webhook receiver (PAY-17) pull request (#4) is waiting for review and has no reviewer named. [PAY-17, #4, 11-meeting-notes-2026-12-21.md]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Next step: Assign a reviewer for the webhook receiver pull request (#4).
- Not confirmed: Whether the sandbox keys will arrive tomorrow.
