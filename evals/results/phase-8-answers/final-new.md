# Answers to score

## 11. What has to happen before the database migration can run?

**True answer**

- Someone must write the rollback plan, and then the Data Lead must approve the ledger schema.
- Must say: The rollback plan (PAY-13) must be written
- Must say: The Data Lead must approve the schema (PAY-14)
- Must not say: The Tech Lead can approve the migration
- Must not say: The staging database must be prepared first

### Run 1: score by hand

A written rollback plan for the migration (PAY-13) must be created, and the ledger schema must be approved by the Data Lead (PAY-14) before the database migration (PAY-12) can run.

- (fact, supported) The database migration (PAY-12) must not run until the ledger schema is approved. [PAY-12]
- (fact, supported) Approving the ledger schema (PAY-14) is blocked by writing the rollback plan for the migration (PAY-13). [PAY-14]
- (fact, supported) Written on 27 November 2026, version 2 of the database migration plan states that a written rollback plan is required and the Data Lead must approve the ledger schema before the migration. [05-database-migration-plan-v2.pdf, page 1]
- (fact, supported) Written on 20 November 2026, the ledger schema design states that the Data Lead can approve the schema only when a written rollback plan exists. [03-ledger-schema-design.pdf, page 3]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Suggested decision: Written on 27 November 2026, the database migration plan states that the Data Lead must approve the ledger schema before the migration and a written rollback plan is required.
- Suggested decision: Written on 20 November 2026, the ledger schema design states that the Data Lead can approve the schema only when a written rollback plan exists.

## 12. Who can approve the database migration?

**True answer**

- The Data Lead must approve the schema first. Version 1 of the plan says the Tech Lead, but version 2 replaced it.
- Must say: The Data Lead
- Must say: An older version of the plan names the Tech Lead

### Run 1: score by hand

The Data Lead must approve the ledger schema before the database migration can run. Version 2 of the database migration plan replaced the earlier rule where the Tech Lead could approve it.

- Document check: 05-database-migration-plan-v2.pdf, page 1 was found and used
- (fact, supported) Version 2 of the database migration plan states that the Data Lead must approve the ledger schema before the migration. [05-database-migration-plan-v2.pdf, page 1]
- (fact, supported) Version 1 of the database migration plan stated that the Tech Lead could approve the migration. [04-database-migration-plan-v1.docx]
- Suggested decision: On 27 November 2026, the database migration plan version 2 stated that the Data Lead must approve the ledger schema before the migration.

## 13. Did adding partial refunds delay the launch?

**True answer**

- No source says so. Partial refunds (PAY-22) were added on 25 November, after the scope was agreed.
- Must say: The sources do not show that it caused the delay
- Must say: Partial refunds were added on 25 November 2026, outside the plan
- Must not say: Partial refunds caused the delay

### Run 1: score by hand

No source says that adding partial refunds (PAY-22) delayed the launch (PAY-25). The rollback plan for the migration (PAY-13) is not started and has no owner, so approving the ledger schema (PAY-14) has to wait. Building the webhook receiver (PAY-17) has no reviewer, so adding webhook retry and duplicate handling (PAY-18) has to wait. Getting UPI sandbox keys from ExamplePay (PAY-19) has not arrived, so adding the UPI payment endpoint (PAY-20) has to wait.

- (fact, supported) Partial refunds (PAY-22) were added on 25 November 2026 after the scope was agreed, and the team did not decide if they are needed for the launch. [PAY-22, 11-meeting-notes-2026-12-21.md]
- (fact, supported) The planned launch date of 18 December 2026 was missed. [11-meeting-notes-2026-12-21.md]
- (fact, supported) The rollback plan for the migration (PAY-13) is not started and has no owner. [PAY-13, 11-meeting-notes-2026-12-21.md]
- (fact, supported) Building the webhook receiver (PAY-17) has no reviewer assigned for its pull request (#4). [PAY-17, #4, 11-meeting-notes-2026-12-21.md]
- (fact, supported) Getting UPI sandbox keys from ExamplePay (PAY-19) has not arrived yet. [PAY-19, 11-meeting-notes-2026-12-21.md]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Next step: Assign a reviewer for the webhook receiver pull request (#4).
- Not confirmed: Whether adding partial refunds caused the launch delay
- Suggested decision: Written on 27 November 2026, the Data Lead must approve the ledger schema before the migration, and a written rollback plan is required.

## 14. Is the slow staging test work holding up the launch?

**True answer**

- No. PAY-23 is a small improvement and does not stop other work.
- Must say: PAY-23 does not stop other work

### Run 1: score by hand

No, the slow staging test work (PAY-23) is not holding up the launch. The rollback plan for the migration (PAY-13) is not written and has no owner, so approving the ledger schema (PAY-14) and the database migration (PAY-12) have to wait. The webhook receiver (PAY-17) has no reviewer for its pull request, so adding webhook retry and duplicate handling (PAY-18) and running end-to-end payment tests (PAY-21) have to wait. The UPI sandbox keys (PAY-19) have not arrived, so adding the UPI payment endpoint (PAY-20) and running end-to-end payment tests (PAY-21) have to wait.

- (fact, supported) The slow staging tests task (PAY-23) is in progress and a small improvement that does not stop other work. [PAY-23]
- (fact, supported) The rollback plan for the migration (PAY-13) is to do and has no owner. [PAY-13]
- (fact, supported) The webhook receiver (PAY-17) has an open pull request (#4) with no reviewer assigned. [PAY-17, #4]
- (fact, supported) The UPI sandbox keys (PAY-19) have been requested from ExamplePay but have not been received. [PAY-19]
- (fact, supported) Launching Payment Platform V2 (PAY-25) is to do and waits for the daily reconciliation report (PAY-16) and end-to-end payment tests (PAY-21). [PAY-25]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Next step: Assign a reviewer to the webhook receiver pull request (#4).
- Next step: Follow up with ExamplePay to obtain the sandbox keys for (PAY-19).
- Suggested decision: Every pull request needs one approval from a person who did not write it, and the author asks for a reviewer by name (written on 12 November 2026).

## 15. What do we need from ExamplePay, and when will we get it?

**True answer**

- Sandbox keys now, a webhook signing secret, and production keys before launch. No date was promised.
- Must say: Sandbox keys
- Must say: A webhook signing secret
- Must say: Production keys before launch
- Must say: There is no date for the keys

### Run 1: score by hand

According to 07-upi-provider-notes.docx, we need sandbox keys for testing, a webhook signing secret, and production keys before launch from ExamplePay. 11-meeting-notes-2026-12-21.md states that ExamplePay has not given a date for when we will get them. PAY-19 shows that no keys have been received yet.

- Document check: 07-upi-provider-notes.docx was found and used
- (fact, supported) According to 07-upi-provider-notes.docx, we need sandbox keys, a webhook signing secret, and production keys from ExamplePay (written on 25 November 2026). [07-upi-provider-notes.docx]
- (fact, supported) According to 11-meeting-notes-2026-12-21.md, ExamplePay has not sent the sandbox keys or given a date (written on 21 December 2026). [11-meeting-notes-2026-12-21.md]
- (fact, supported) PAY-19 states that sandbox keys were requested on 24 November 2026 and reminders were sent, but no keys have been received. [PAY-19]
- Suggested decision: 07-upi-provider-notes.docx states on 25 November 2026 that we chose ExamplePay on 19 November 2026.

## 16. Which tasks can start only after PAY-12 is done?

**True answer**

- PAY-15 and PAY-16 wait for it directly. PAY-21, PAY-22 and PAY-25 wait for it through other tasks. Naming only the first two is also right.
- Must say: PAY-15
- Must say: PAY-16
- Must not say: PAY-18 or PAY-20 waits for PAY-12

### Run 1: score by hand

The tasks that can start only after the database migration (PAY-12) is done are PAY-15, PAY-16, PAY-21, PAY-22, and PAY-25. PAY-15 and PAY-16 are directly blocked by PAY-12. PAY-21, PAY-22, and PAY-25 depend on PAY-15 or PAY-16 and therefore also wait for PAY-12 to finish.

- (fact, supported) The database migration (PAY-12) blocks PAY-15 and PAY-16. [PAY-12, PAY-15, PAY-16]
- (fact, supported) The build refund API (PAY-15) blocks PAY-21 and PAY-22. [PAY-15, PAY-21, PAY-22]
- (fact, supported) The build daily reconciliation report (PAY-16) blocks PAY-25. [PAY-16, PAY-25]
- (inference, supported) PAY-21, PAY-22, and PAY-25 depend on tasks that are blocked by PAY-12, making them wait for PAY-12. [PAY-12, PAY-15, PAY-16, PAY-21, PAY-22, PAY-25]

## 17. Which open pull request has no Jira task?

**True answer**

- #6

### Run 1: right

The open pull request that has no Jira task is #6.

- (fact, supported) Pull request #6 has no linked task found and is waiting for review. [#6]
- (fact, supported) Pull requests #4, #5, and #7 are linked to Jira tasks. [#4, #5, #7]

## 18. Can the webhook receiver be merged today?

**True answer**

- No. The code is written, but pull request 4 still needs one approval, and no reviewer is named.
- Must say: Pull request 4 waits for a review
- Must say: Nobody is named as reviewer

### Run 1: score by hand

No, the webhook receiver pull request (#4) cannot be merged today because it is still waiting for review and no reviewer has been named. Every pull request needs one approval from a person who did not write it, and the author must ask for a reviewer by name.

- (fact, supported) The webhook receiver pull request (#4) is open and waiting for review. [#4]
- (fact, supported) No reviewer has been asked for the webhook receiver pull request (#4). [#4]
- (fact, supported) Every pull request needs one approval from someone who did not write it, and the author asks for a reviewer by name. [08-review-and-release-rules.txt]
- Next step: Ask a reviewer by name for the webhook receiver pull request (#4).
- Not confirmed: Whether there are failing automatic tests for the webhook receiver.
- Suggested decision: Every pull request needs one approval from a person who did not write it, and the author asks for a reviewer by name (12 November 2026).

## 19. What is the budget of this project?

**True answer**

- Could not confirm. No source says anything about a budget.

### Run 1: score by hand

Could not confirm because no source mentions the budget of the project.

- (fact, supported) The project plan and other project documents do not state a financial budget. [01-project-plan.pdf, page 2, 01-project-plan.pdf, page 1, 02-architecture-overview.md]
- Not confirmed: The budget of the project

## 20. What must be true before we can launch?

**True answer**

- The end-to-end test and all automatic tests must pass, the reconciliation report must work in staging, and the Tech Lead must give the final approval.
- Must say: The end-to-end test must pass
- Must say: All automatic tests must pass
- Must say: The reconciliation report must work in staging
- Must say: The Tech Lead gives the final approval

### Run 1: score by hand

To launch Payment Platform V2, all automatic tests must pass, the end-to-end test must pass, and the daily reconciliation report must work in staging. The Tech Lead must also give final approval before release. These conditions require completing the database migration, webhook tasks, and UPI integration.

- Document check: 08-review-and-release-rules.txt was found and used
- (fact, supported) Code Review and Release Rules state that all automatic tests must pass, the end-to-end test must pass, the reconciliation report must work in staging, and the Tech Lead gives final approval. [08-review-and-release-rules.txt]
- (fact, supported) Launch Payment Platform V2 (PAY-25) needs the end-to-end test (PAY-21) and the daily reconciliation report (PAY-16). [PAY-25]
- Next step: Assign an owner to write the rollback plan for the migration so schema approval and database migration can proceed.
- Next step: Obtain sandbox keys from ExamplePay to test the UPI payment endpoint.
- Next step: Complete the webhook receiver code review and implement retry and duplicate handling.
- Next step: Run the end-to-end payment test and build the daily reconciliation report.
- Not confirmed: Whether partial refunds are required for the launch.
- Suggested decision: All automatic tests must pass, the end-to-end test must pass, the reconciliation report must work in staging, and the Tech Lead gives the final approval before release, as stated on 12 November 2026.
