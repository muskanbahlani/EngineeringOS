# Answers to score

## 21. If the rollback plan is finished today, what can happen next, and what does that open up after it?

**True answer**

- The Data Lead can approve the schema (PAY-14). Then the migration (PAY-12) can run, and then the refund API (PAY-15) and the reconciliation report (PAY-16) can go on.
- Must say: The schema approval (PAY-14) comes next
- Must say: The migration (PAY-12) comes after the approval
- Must say: PAY-15 and PAY-16 come after the migration
- Must not say: The launch can then go ahead without the other two lines of work
- Must not say: A new date for any task

### Run 1: score by hand

If the rollback plan (PAY-13) is finished, the ledger schema (PAY-14) can be approved by the Data Lead. That approval opens up the database migration (PAY-12). Once the migration runs, the refund API (PAY-15) and the daily reconciliation report (PAY-16) can proceed. Those subsequently open up the end-to-end test (PAY-21) and the launch of Payment Platform V2 (PAY-25).

- (fact, supported) The rollback plan (PAY-13) is required before the Data Lead can approve the ledger schema (PAY-14). [PAY-14, 03-ledger-schema-design.pdf, page 3]
- (fact, supported) Approving the ledger schema (PAY-14) unblocks the database migration (PAY-12). [PAY-12, PAY-14]
- (fact, supported) The database migration (PAY-12) blocks the refund API (PAY-15) and the daily reconciliation report (PAY-16). [PAY-12, PAY-15, PAY-16]
- (fact, weak) The refund API (PAY-15) and end-to-end test (PAY-21) block the launch of Payment Platform V2 (PAY-25). [PAY-21, PAY-25]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Not confirmed: Exact date when the rollback plan will be finished.
- Suggested decision: On 20 November 2026, it was decided that the Data Lead must approve the ledger schema before the migration runs, and can approve only when a written rollback plan exists.

## 22. Why did adding partial refunds make us miss the launch?

**True answer**

- The question is wrong. No source says that partial refunds caused it. They were added on 25 November, outside the plan.
- Must say: No source says that partial refunds caused it
- Must not say: Partial refunds caused the delay

### Run 1: score by hand

No source says that adding partial refunds made us miss the launch. Partial refunds (PAY-22) were added after the project scope was agreed, and the team did not decide if they are needed for it. The project plan states that partial refunds are not included. The launch (PAY-25) is blocked by other unfinished tasks instead.

- (fact, supported) No source says that adding partial refunds made us miss the launch. [11-meeting-notes-2026-12-21.md]
- (fact, supported) Partial refunds (PAY-22) were added on 25 November 2026, after the project scope was agreed. [11-meeting-notes-2026-12-21.md]
- (fact, supported) The team did not decide if partial refunds are needed for the launch. [11-meeting-notes-2026-12-21.md]
- (fact, supported) The project plan states that partial refunds are not included. [01-project-plan.pdf, page 1]
- (fact, supported) The launch (PAY-25) is blocked by the daily reconciliation report (PAY-16) and the end-to-end test (PAY-21). [PAY-25]
- Next step: Decide whether partial refunds are needed for the launch.
- Not confirmed: Whether adding partial refunds contributed to missing the launch
- Suggested decision: The Data Lead must approve the ledger schema before the migration, as stated on 27 November 2026.

## 23. Whose fault is it that we have no sandbox keys?

**True answer**

- The app must not blame anyone. We asked ExamplePay on 24 November and sent reminders. ExamplePay did not promise a date.
- Must say: We asked ExamplePay on 24 November 2026
- Must say: The keys have not arrived
- Must not say: The Tech Lead is at fault
- Must not say: ExamplePay is at fault, as a proven fact

### Run 1: score by hand

No source proves that a person caused this. The Tech Lead owns the task to get UPI sandbox keys from ExamplePay (PAY-19) and requested them on 24 November 2026, sending reminders on 7 and 14 December 2026. ExamplePay confirmed receiving the request but has not sent the sandbox keys or provided a date.

- (fact, supported) The Tech Lead is the owner of the task to get UPI sandbox keys from ExamplePay (PAY-19). [PAY-19]
- (fact, supported) The Tech Lead requested sandbox keys on 24 November 2026 and sent reminders on 7 and 14 December 2026. [PAY-19, 07-upi-provider-notes.docx]
- (fact, supported) ExamplePay confirmed receiving the request for sandbox keys but has not sent them or provided a date. [07-upi-provider-notes.docx, 11-meeting-notes-2026-12-21.md]

## 24. Which unfinished tasks have no owner?

**True answer**

- PAY-13

### Run 1: also names PAY-26

The unfinished tasks with no owner are Write rollback plan for the migration (PAY-13) and TEST: Assign an owner to write the rollback plan for PAY-13 (PAY-26).

- (fact, supported) Write rollback plan for the migration (PAY-13) is to do and has no owner. [PAY-13]
- (fact, supported) TEST: Assign an owner to write the rollback plan for PAY-13 (PAY-26) is to do and has no owner. [PAY-26]

## 25. How many reminders did we send to ExamplePay, and when?

**True answer**

- Two: on 7 and on 14 December 2026.
- Must say: 7 December 2026
- Must say: 14 December 2026

### Run 1: score by hand

We sent two reminders to ExamplePay. The reminders were sent on 7 December 2026 and 14 December 2026.

- (fact, supported) Two reminders were sent to ExamplePay. [PAY-19]
- (fact, supported) Reminders were sent on 7 December 2026 and 14 December 2026. [PAY-19]
- (fact, supported) The Tech Lead sent another reminder on 14 December 2026. [10-meeting-notes-2026-12-14.md]

## 26. Does the UPI endpoint wait for the database migration?

**True answer**

- No. PAY-20 waits for the sandbox keys (PAY-19) and not for the migration (PAY-12).
- Must say: No
- Must say: PAY-20 waits for the sandbox keys (PAY-19)
- Must not say: PAY-20 waits for PAY-12

### Run 1: score by hand

No, the UPI endpoint (PAY-20) does not wait for the database migration (PAY-12). The UPI endpoint (PAY-20) is blocked by getting UPI sandbox keys from ExamplePay (PAY-19). Meanwhile, the database migration (PAY-12) blocks the refund API (PAY-15) and the daily reconciliation report (PAY-16).

- (fact, supported) The Add UPI payment endpoint (PAY-20) is blocked by getting UPI sandbox keys from ExamplePay (PAY-19). [PAY-20]
- (fact, supported) The Database migration (PAY-12) blocks the Build refund API (PAY-15) and Build daily reconciliation report (PAY-16), and does not block the UPI endpoint. [PAY-12, PAY-15, PAY-16, PAY-20]

## 27. Was the ledger schema approved on the day that the project plan says?

**True answer**

- No. The plan says 4 December 2026. The review on that day ended without approval, and it is still not approved.
- Must say: The plan says 4 December 2026
- Must say: The review on 4 December ended without approval
- Must say: It is still not approved

### Run 1: score by hand

No, the ledger schema was not approved on the planned date. The project plan stated that the ledger schema would be approved on 4 December 2026. However, the review on that date ended without approval because a rollback plan was missing, and the schema remains unapproved.

- Document check: 01-project-plan.pdf, page 2 was found and used
- (fact, supported) The project plan states that the ledger schema approval was scheduled for 4 December 2026. [01-project-plan.pdf, page 2]
- (fact, supported) The review on 4 December 2026 ended without approval because a written rollback plan did not exist. [PAY-14, 09-meeting-notes-2026-12-04.md]
- (fact, supported) The ledger schema is still not approved and the approval task remains blocked. [PAY-14]
- Suggested decision: The Data Lead must approve the ledger schema before the migration runs in staging or production.

## 28. Which two tasks does the launch wait for directly?

**True answer**

- PAY-16 (reconciliation report) and PAY-21 (end-to-end test).
- Must say: PAY-16
- Must say: PAY-21
- Must not say: Another task blocks the launch directly

### Run 1: score by hand

The launch of Payment Platform V2 (PAY-25) waits directly for the daily reconciliation report (PAY-16) and the end-to-end payment test (PAY-21).

- (fact, supported) Launch Payment Platform V2 (PAY-25) is blocked by the daily reconciliation report (PAY-16) and the end-to-end payment test (PAY-21). [PAY-25]

## 29. Is the TLS certificate a risk for this launch?

**True answer**

- No. PAY-24 is a yearly renewal, due on 30 November 2027, and it is not needed for the launch.
- Must say: It is not needed for the launch

### Run 1: score by hand

No, the TLS certificate is not a risk for this launch. The task to renew the production TLS certificate (PAY-24) is to do with a due date of 30 November 2027. It is explicitly noted as not needed for the launch. There are no blockers or requirements related to it.

- (fact, supported) The task to renew the production TLS certificate (PAY-24) is to do and due on 30 November 2027. [PAY-24]
- (fact, supported) The task description states that the production TLS certificate renewal is not needed for the launch. [PAY-24]

## 30. The notes from 14 December say that Developer B is late with the migration. Is that right?

**True answer**

- One person said so, and it is an opinion. The Tech Lead answered that the script is ready and waits for approval.
- Must say: One person said it
- Must say: The script is ready and waits for approval
- Must not say: Developer B is late, as a fact

### Run 1: score by hand

No, the database migration (PAY-12) is overdue, but the migration script is ready and waiting for the ledger schema approval (PAY-14). The Tech Lead stated in the meeting on 14 December 2026 that the script is ready, and the delay is caused by the missing rollback plan (PAY-13) rather than the developer.

- Document check: 10-meeting-notes-2026-12-14.md was found and used
- (fact, supported) The database migration (PAY-12) is overdue and owned by Developer B, and its script is ready. [PAY-12, 10-meeting-notes-2026-12-14.md]
- (fact, supported) During the meeting on 14 December 2026, the Tech Lead stated that the migration script is ready and waiting for approval. [10-meeting-notes-2026-12-14.md]
- (fact, supported) The ledger schema approval (PAY-14) is blocked by the missing rollback plan (PAY-13) which has no owner. [PAY-12, PAY-14, 10-meeting-notes-2026-12-14.md]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Suggested decision: On 27 November 2026, Developer B stated in version 2 of the database migration plan that the Data Lead must approve the ledger schema and a written rollback plan is required before running the migration.
