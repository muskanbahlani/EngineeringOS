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

Nobody has started writing the steps to return to the old tables (PAY-13), so approving the ledger schema (PAY-14) and the database migration (PAY-12) have to wait. The pull request for receiving payment status messages from the provider (PAY-17) has no reviewer, so adding webhook retry and duplicate handling (PAY-18) and running the end-to-end payment test (PAY-21) have to wait. The test keys from ExamplePay (PAY-19) have not arrived, so adding the UPI payment endpoint (PAY-20) and running the end-to-end payment test (PAY-21) have to wait.

- (fact, supported) Writing the steps to return to the old tables (PAY-13) has no owner and holds up approving the ledger schema (PAY-14) and the database migration (PAY-12). [PAY-13, PAY-14]
- (fact, supported) The pull request (#4) for receiving payment status messages from the provider (PAY-17) has no reviewer, holding up adding webhook retry and duplicate handling (PAY-18). [PAY-17, #4]
- (fact, supported) The test keys from ExamplePay (PAY-19) have not arrived yet, holding up adding the UPI payment endpoint (PAY-20). [PAY-19, PAY-20]
- Next step: Assign an owner to write the steps to return to the old tables (PAY-13).
- Next step: Ask someone to review the pull request (#4) for receiving payment status messages from the provider (PAY-17).
- Next step: Follow up with ExamplePay to obtain the sandbox test keys (PAY-19).

### Run 2: score by hand

Nobody has started writing the rollback plan for the migration (PAY-13), so approving the ledger schema (PAY-14) and the database migration (PAY-12) have to wait. Nobody has been asked to review the webhook receiver pull request (#4) for building the webhook receiver (PAY-17), so adding webhook retry and duplicate handling (PAY-18) and running the end-to-end payment test (PAY-21) have to wait. The sandbox keys have not arrived from ExamplePay (PAY-19), so adding the UPI payment endpoint (PAY-20) and running the end-to-end payment test (PAY-21) have to wait.

- (fact, supported) The rollback plan for the migration (PAY-13) has no owner and is not done. [PAY-13, 11-meeting-notes-2026-12-21.md]
- (fact, supported) The webhook receiver (PAY-17) has an open pull request (#4) with no reviewer assigned. [PAY-17, #4, 11-meeting-notes-2026-12-21.md]
- (fact, supported) ExamplePay has not sent the sandbox keys for getting sandbox keys (PAY-19). [PAY-19, 11-meeting-notes-2026-12-21.md]
- (fact, supported) The planned launch date of 18 December 2026 was missed. [01-project-plan.pdf, page 2, 11-meeting-notes-2026-12-21.md]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Next step: Assign a reviewer to the webhook receiver pull request (#4).
- Suggested decision: On 27 November 2026, it was decided that the Data Lead must approve the ledger schema before the migration.

### Run 3: score by hand

Nobody has started writing the rollback plan for the migration (PAY-13), so approving the ledger schema (PAY-14) and the database migration (PAY-12) have to wait. Nobody has reviewed the webhook receiver (PAY-17), so adding webhook retry and duplicate handling (PAY-18) and running end-to-end payment tests (PAY-21) have to wait. ExamplePay has not sent the keys for getting UPI sandbox keys (PAY-19), so adding the UPI payment endpoint (PAY-20) and running end-to-end payment tests (PAY-21) have to wait.

- (fact, supported) Writing the rollback plan for the migration (PAY-13) has no owner and is to do. [PAY-13]
- (fact, supported) The pull request for building the webhook receiver (PAY-17) is waiting for review with no reviewer named. [#4, 11-meeting-notes-2026-12-21.md]
- (fact, supported) ExamplePay has not sent the sandbox keys for getting UPI sandbox keys (PAY-19). [PAY-19, 11-meeting-notes-2026-12-21.md]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Next step: Assign a reviewer to the webhook receiver pull request (#4).
