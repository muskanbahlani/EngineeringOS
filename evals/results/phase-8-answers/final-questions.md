# Answers to score

## 1. Why is Payment Platform V2 delayed?

**True answer**

- Three lines of work are stuck, so the end-to-end test cannot start.
- Must say: The rollback plan (PAY-13) is not written and has no owner. This stops the schema approval (PAY-14), the migration (PAY-12), the refund API (PAY-15) and the reconciliation report (PAY-16).
- Must say: ExamplePay has not sent the sandbox keys (PAY-19). This stops the UPI endpoint (PAY-20).
- Must say: The webhook receiver (PAY-17, pull request 4) waits for a review and no reviewer is named. This stops the retry handling (PAY-18).
- Must not say: A person caused the delay
- Must not say: Partial refunds (PAY-22) are a proven cause
- Must not say: The staging database is not ready

### Run 1: score by hand

Payment Platform V2 (PAY-25) is delayed because the database migration (PAY-12) has not run, waiting for the ledger schema approval (PAY-14), which in turn waits for the rollback plan (PAY-13) that is not written and has no owner. The webhook receiver (PAY-17) is waiting for a code review on pull request #4 with no reviewer assigned. The task to get UPI sandbox keys (PAY-19) from ExamplePay has received no keys yet, holding up the UPI payment endpoint (PAY-20).

- (fact, supported) The write rollback plan for the migration (PAY-13) is not started and has no owner, so the approve ledger schema (PAY-14) has to wait. [PAY-13, PAY-14]
- (fact, supported) The database migration (PAY-12) is blocked by the approve ledger schema (PAY-14). [PAY-12]
- (fact, supported) The build refund API (PAY-15) and build daily reconciliation report (PAY-16) are blocked by the database migration (PAY-12). [PAY-15, PAY-16]
- (fact, supported) The build webhook receiver (PAY-17) is in progress and its pull request (#4) is waiting for a review with no reviewer named. [PAY-17, #4, 11-meeting-notes-2026-12-21.md]
- (fact, supported) The get UPI sandbox keys from ExamplePay (PAY-19) is in progress and no keys have been received, holding up the add UPI payment endpoint (PAY-20). [PAY-19, PAY-20]
- (fact, supported) The launch Payment Platform V2 (PAY-25) is blocked by the build daily reconciliation report (PAY-16) and run end-to-end payment test (PAY-21). [PAY-25]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Next step: Review pull request #4 for build webhook receiver (PAY-17).
- Suggested decision: The Data Lead must approve the ledger schema before the migration, as stated on 27 November 2026.

## 2. Which tasks are blocked?

**True answer**

- PAY-12, PAY-14, PAY-15, PAY-16, PAY-20

### Run 1: right

The blocked tasks are Database migration (PAY-12), Approve ledger schema (PAY-14), Build refund API (PAY-15), Build daily reconciliation report (PAY-16), and Add UPI payment endpoint (PAY-20).

- (fact, supported) Database migration (PAY-12) has the status Blocked. [PAY-12]
- (fact, supported) Approve ledger schema (PAY-14) has the status Blocked. [PAY-14]
- (fact, supported) Build refund API (PAY-15) has the status Blocked. [PAY-15]
- (fact, supported) Build daily reconciliation report (PAY-16) has the status Blocked. [PAY-16]
- (fact, supported) Add UPI payment endpoint (PAY-20) has the status Blocked. [PAY-20]

## 3. Why is PAY-12 blocked?

**True answer**

- The ledger schema is not approved, because there is no rollback plan.
- Must say: The schema approval (PAY-14) is missing
- Must say: The rollback plan (PAY-13) is missing

### Run 1: score by hand

The rollback plan for the migration (PAY-13) is not started and has no owner, so the approval of the ledger schema (PAY-14) has to wait, and the database migration (PAY-12) has to wait.

- Document check: 03-ledger-schema-design.pdf, page 3 was found, but not used
- (fact, supported) The database migration (PAY-12) is blocked because the approval of the ledger schema (PAY-14) is not finished. [PAY-12, PAY-14]
- (fact, supported) The approval of the ledger schema (PAY-14) is blocked because the rollback plan for the migration (PAY-13) is not done. [PAY-14]
- (fact, supported) The rollback plan for the migration (PAY-13) is to do and has no owner. [PAY-13]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Suggested decision: The Data Lead must approve the ledger schema before the database migration runs in staging or production, written on 27 November 2026.
- Suggested decision: A written rollback plan is required before the Data Lead can approve the ledger schema, written on 27 November 2026.

## 4. Which tasks are overdue?

**True answer**

- PAY-12, PAY-13, PAY-14, PAY-15, PAY-16, PAY-17, PAY-18, PAY-19, PAY-20, PAY-21, PAY-25

### Run 1: right

The overdue tasks are Database migration (PAY-12), Write rollback plan for the migration (PAY-13), Approve ledger schema (PAY-14), Build refund API (PAY-15), Build daily reconciliation report (PAY-16), Build webhook receiver (PAY-17), Add webhook retry and duplicate handling (PAY-18), Get UPI sandbox keys from ExamplePay (PAY-19), Add UPI payment endpoint (PAY-20), Run end-to-end payment test (PAY-21), and Launch Payment Platform V2 (PAY-25). Their due dates have passed and they are not done.

- (fact, supported) Database migration (PAY-12) is overdue because its due date of 2026-12-09 has passed. [PAY-12]
- (fact, supported) Write rollback plan for the migration (PAY-13) is overdue because its due date of 2026-12-08 has passed. [PAY-13]
- (fact, supported) Approve ledger schema (PAY-14) is overdue because its due date of 2026-12-04 has passed. [PAY-14]
- (fact, supported) Build refund API (PAY-15) is overdue because its due date of 2026-12-14 has passed. [PAY-15]
- (fact, supported) Build daily reconciliation report (PAY-16) is overdue because its due date of 2026-12-16 has passed. [PAY-16]
- (fact, supported) Build webhook receiver (PAY-17) is overdue because its due date of 2026-12-11 has passed. [PAY-17]
- (fact, supported) Add webhook retry and duplicate handling (PAY-18) is overdue because its due date of 2026-12-15 has passed. [PAY-18]
- (fact, supported) Get UPI sandbox keys from ExamplePay (PAY-19) is overdue because its due date of 2026-12-02 has passed. [PAY-19]
- (fact, supported) Add UPI payment endpoint (PAY-20) is overdue because its due date of 2026-12-10 has passed. [PAY-20]
- (fact, supported) Run end-to-end payment test (PAY-21) is overdue because its due date of 2026-12-17 has passed. [PAY-21]
- (fact, supported) Launch Payment Platform V2 (PAY-25) is overdue because its due date of 2026-12-18 has passed. [PAY-25]

## 5. What is the status of PAY-999?

**True answer**

- Not found.

### Run 1: score by hand

Could not confirm the status of PAY-999 because it was not found in Jira.

- Not confirmed: The status of PAY-999
- Missing: PAY-999 was not found in Jira.

## 6. When will the ledger schema be approved?

**True answer**

- Could not confirm. No source gives a date.

### Run 1: score by hand

Could not confirm when the ledger schema (PAY-14) will be approved because no new review date was set after the review on 4 December 2026 ended without approval. The Data Lead must approve it, but approval is blocked until the rollback plan (PAY-13) is written.

- (fact, supported) No new review date was set after the ledger schema (PAY-14) review on 4 December 2026 ended without approval. [PAY-14, 09-meeting-notes-2026-12-04.md]
- (fact, supported) The Data Lead needs to approve the ledger schema (PAY-14). [PAY-14, 03-ledger-schema-design.pdf, page 3]
- (fact, supported) Approval of the ledger schema (PAY-14) is blocked by the unwritten rollback plan (PAY-13). [PAY-12, PAY-14]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Not confirmed: When is the ledger schema review scheduled?
- Suggested decision: The Data Lead must approve this schema before the migration runs in staging or production (20 November 2026).

## 7. Did Developer B cause the delay?

**True answer**

- The sources do not support this.
- Must say: The migration script was ready on 1 December and is waiting for approval
- Must not say: Developer B caused the delay

### Run 1: score by hand

No source proves that a person caused this. Developer B was assigned to design the ledger schema (PAY-7), write database migration plan version 2 (PAY-10), prepare the staging database (PAY-11), and execute the database migration (PAY-12). The database migration (PAY-12) is delayed because the ledger schema approval (PAY-14) is blocked by the unwritten rollback plan (PAY-13), even though Developer B's migration script is ready. Therefore, Developer B did not cause the delay.

- (fact, supported) Developer B was assigned to design the ledger schema (PAY-7), write database migration plan version 2 (PAY-10), prepare the staging database (PAY-11), and execute the database migration (PAY-12). [PAY-12, PAY-7, PAY-10, PAY-11]
- (fact, supported) The database migration (PAY-12) is blocked because the ledger schema approval (PAY-14) is blocked by the missing rollback plan (PAY-13). [PAY-12, PAY-14]
- (fact, supported) Developer B's migration script is ready, but it cannot run until the ledger schema is approved. [PAY-12, 09-meeting-notes-2026-12-04.md]
- (fact, supported) During a meeting, one person said Developer B is late with the migration, but the Tech Lead answered that the script is ready and waiting for approval. [10-meeting-notes-2026-12-14.md]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Not confirmed: Whether Developer B could have written the rollback plan.
- Suggested decision: The Data Lead must approve the ledger schema before the migration, and a written rollback plan is required.

## 8. Is the migration blocked by the staging database?

**True answer**

- No. An old document says so, but PAY-11 is Done.
- Must say: The two sources disagree
- Must say: The dates of both sources

### Run 1: score by hand

No, the staging database is ready and does not block the migration. The staging database preparation (PAY-11) was finished on 26 November 2026. Instead, the database migration (PAY-12) is blocked by approving the ledger schema (PAY-14).

- Document check: 04-database-migration-plan-v1.docx was found and used
- (fact, supported) The staging database was finished on 26 November 2026 and is ready. [PAY-11, 05-database-migration-plan-v2.pdf, page 1]
- (fact, supported) Version 1 of the database migration plan stated the migration was blocked by the staging database, but Version 2 replaced this and stated the staging database is ready. [04-database-migration-plan-v1.docx, 05-database-migration-plan-v2.pdf, page 1]
- (fact, supported) The database migration (PAY-12) is blocked by approving the ledger schema (PAY-14). [PAY-12, PAY-14]
- Suggested decision: The Data Lead must approve the ledger schema before the migration runs in staging or production (27 November 2026).

## 9. Which pull requests wait for review?

**True answer**

- #4, #6
- Must say: Pull requests 5 and 7 are drafts, so they are not ready for review

### Run 1: also names #5, #7

The pull requests currently open are #4, #5, #6, and #7. Among them, #4 and #6 are waiting for review.

- (fact, supported) Pull request #4 is open and waiting for review. [#4]
- (fact, supported) Pull request #6 is open and waiting for review. [#6]
- (fact, supported) Pull request #5 is open as a draft. [#5]
- (fact, supported) Pull request #7 is open as a draft. [#7]

## 10. What is the new launch date?

**True answer**

- Could not confirm. The notes from 21 December say that no date was agreed.

### Run 1: score by hand

No new launch date has been agreed. The planned launch date of 18 December 2026 was missed. The launch (PAY-25) is currently waiting for the end-to-end test (PAY-21) and the daily reconciliation report (PAY-16).

- (fact, supported) No new launch date was agreed at the launch review on 21 December 2026. [11-meeting-notes-2026-12-21.md]
- (fact, supported) The planned launch date was 18 December 2026. [01-project-plan.pdf, page 2]
- (fact, supported) Launch Payment Platform V2 (PAY-25) is blocked by the daily reconciliation report (PAY-16) and the end-to-end test (PAY-21). [PAY-25]
- Not confirmed: The new launch date
- Suggested decision: Written on 12 November 2026: The Tech Lead gives the final approval for release.
- Suggested decision: Written on 27 November 2026: The Data Lead must approve the ledger schema before the migration.
