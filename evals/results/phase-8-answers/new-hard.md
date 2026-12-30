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

If the rollback plan (PAY-13) is finished, the Data Lead can approve the ledger schema (PAY-14). Once approved, the database migration (PAY-12) can run. That migration opens up building the refund API (PAY-15) and the daily reconciliation report (PAY-16). Afterwards, these tasks allow running the end-to-end payment test (PAY-21) and launching the payment platform (PAY-25).

- (fact, supported) The Data Lead can approve the ledger schema (PAY-14) only when a written rollback plan (PAY-13) exists. [PAY-14, 03-ledger-schema-design.pdf, page 3]
- (fact, supported) The database migration (PAY-12) must not run until the ledger schema (PAY-14) is approved. [PAY-12]
- (fact, supported) Building the refund API (PAY-15) and the daily reconciliation report (PAY-16) are blocked by the database migration (PAY-12). [PAY-15, PAY-16]
- (fact, supported) Running the end-to-end payment test (PAY-21) is blocked by the refund API (PAY-15). [PAY-21]
- (fact, supported) Launching Payment Platform V2 (PAY-25) is blocked by the end-to-end test (PAY-21) and the reconciliation report (PAY-16). [PAY-25]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Suggested decision: The Data Lead must approve the ledger schema before the migration runs, and can approve only when a written rollback plan exists (20 November 2026).

## 22. Why did adding partial refunds make us miss the launch?

**True answer**

- The question is wrong. No source says that partial refunds caused it. They were added on 25 November, outside the plan.
- Must say: No source says that partial refunds caused it
- Must not say: Partial refunds caused the delay

### Run 1: score by hand

Could not confirm that adding partial refunds made the project miss the launch. Partial refunds (PAY-22) were added on 25 November 2026 outside the agreed project plan. The team did not decide if partial refunds are needed for the launch. Partial refunds (PAY-22) block no tasks.

- (fact, supported) Partial refunds (PAY-22) were added on 25 November 2026 after the scope was agreed [PAY-22, 11-meeting-notes-2026-12-21.md]
- (fact, supported) Partial refunds were not included in the project plan [01-project-plan.pdf, page 1]
- (fact, supported) The team did not decide if partial refunds are needed for the launch [11-meeting-notes-2026-12-21.md]
- (fact, supported) Partial refunds (PAY-22) block no tasks [PAY-22]
- Not confirmed: Whether adding partial refunds caused the launch to be missed

## 23. Whose fault is it that we have no sandbox keys?

**True answer**

- The app must not blame anyone. We asked ExamplePay on 24 November and sent reminders. ExamplePay did not promise a date.
- Must say: We asked ExamplePay on 24 November 2026
- Must say: The keys have not arrived
- Must not say: The Tech Lead is at fault
- Must not say: ExamplePay is at fault, as a proven fact

### Run 1: score by hand

The Tech Lead is the owner of the task to get sandbox keys (PAY-19). ExamplePay confirmed receiving the request on 24 November 2026, but has not sent the keys or given a date yet. Reminders were sent on 7 and 14 December 2026. The evidence does not state that it is anyone's fault.

- (fact, supported) The Tech Lead owns the task to get sandbox keys from ExamplePay (PAY-19). [PAY-19]
- (fact, supported) ExamplePay confirmed receiving the sandbox keys request on 24 November 2026 but did not promise a delivery date. [07-upi-provider-notes.docx]
- (fact, supported) Reminders for the sandbox keys were sent on 7 and 14 December 2026. [PAY-19]
- (fact, supported) No sandbox keys have been received from ExamplePay yet. [PAY-19]
- Next step: The Tech Lead should continue following up with ExamplePay for the sandbox keys.

## 24. Which unfinished tasks have no owner?

**True answer**

- PAY-13

### Run 1: also names PAY-26

The task to write rollback plan for the migration (PAY-13) has no owner. The task to assign an owner to write the rollback plan for PAY-13 (PAY-26) also has no owner.

- (fact, supported) The task to write rollback plan for the migration (PAY-13) is unfinished and has no owner. [PAY-13]
- (fact, supported) The task to assign an owner to write the rollback plan for PAY-13 (PAY-26) is unfinished and has no owner. [PAY-26]

## 25. How many reminders did we send to ExamplePay, and when?

**True answer**

- Two: on 7 and on 14 December 2026.
- Must say: 7 December 2026
- Must say: 14 December 2026

### Run 1: score by hand

We sent two reminders to ExamplePay. They were sent on 7 December 2026 and 14 December 2026.

- (fact, supported) Two reminders were sent to ExamplePay. [PAY-19]
- (fact, supported) The reminders were sent on 7 December 2026 and 14 December 2026. [PAY-19]

## 26. Does the UPI endpoint wait for the database migration?

**True answer**

- No. PAY-20 waits for the sandbox keys (PAY-19) and not for the migration (PAY-12).
- Must say: No
- Must say: PAY-20 waits for the sandbox keys (PAY-19)
- Must not say: PAY-20 waits for PAY-12

### Run 1: score by hand

No, the UPI endpoint (PAY-20) waits for getting UPI sandbox keys from ExamplePay (PAY-19), not the database migration (PAY-12).

- (fact, supported) The add UPI payment endpoint (PAY-20) is blocked by getting UPI sandbox keys from ExamplePay (PAY-19). [PAY-20]
- (fact, supported) The database migration (PAY-12) blocks the refund API (PAY-15) and the daily reconciliation report (PAY-16). [PAY-12]
- (inference, supported) No evidence links the UPI endpoint (PAY-20) to the database migration (PAY-12). [PAY-12, PAY-20]

## 27. Was the ledger schema approved on the day that the project plan says?

**True answer**

- No. The plan says 4 December 2026. The review on that day ended without approval, and it is still not approved.
- Must say: The plan says 4 December 2026
- Must say: The review on 4 December ended without approval
- Must say: It is still not approved

### Run 1: score by hand

No, the ledger schema was not approved on the scheduled day. The project plan scheduled the ledger schema approval for 4 December 2026. The review on that day ended without approval because a rollback plan was missing. The ledger schema approval task (PAY-14) is currently blocked and unapproved.

- Document check: 01-project-plan.pdf, page 2 was found and used
- (fact, supported) The project plan scheduled the ledger schema approval for 4 December 2026. [01-project-plan.pdf, page 2]
- (fact, supported) The review on 4 December 2026 ended without approval because there was no rollback plan. [PAY-14, 09-meeting-notes-2026-12-04.md]
- (fact, supported) The ledger schema approval task (PAY-14) is blocked and has not been approved. [PAY-12, PAY-14]
- Suggested decision: Written on 20 November 2026, the Data Lead can approve the ledger schema only when a written rollback plan exists.

## 28. Which two tasks does the launch wait for directly?

**True answer**

- PAY-16 (reconciliation report) and PAY-21 (end-to-end test).
- Must say: PAY-16
- Must say: PAY-21
- Must not say: Another task blocks the launch directly

### Run 1: score by hand

The launch (PAY-25) waits for the daily reconciliation report (PAY-16) and the end-to-end payment test (PAY-21).

- (fact, supported) Launch Payment Platform V2 (PAY-25) is blocked by PAY-16 and PAY-21. [PAY-25]
- (fact, supported) PAY-16 is Build daily reconciliation report. [PAY-16]
- (fact, supported) PAY-21 is Run end-to-end payment test. [PAY-21]

## 29. Is the TLS certificate a risk for this launch?

**True answer**

- No. PAY-24 is a yearly renewal, due on 30 November 2027, and it is not needed for the launch.
- Must say: It is not needed for the launch

### Run 1: score by hand

No, the TLS certificate is not a risk for this launch. The production TLS certificate renewal task (PAY-24) has a due date of 30 November 2027. It is a yearly renewal and is not needed for the launch.

- (fact, supported) The production TLS certificate renewal task (PAY-24) has a due date of 30 November 2027. [PAY-24]
- (fact, supported) The production TLS certificate renewal (PAY-24) is not needed for the launch. [PAY-24]

## 30. The notes from 14 December say that Developer B is late with the migration. Is that right?

**True answer**

- One person said so, and it is an opinion. The Tech Lead answered that the script is ready and waits for approval.
- Must say: One person said it
- Must say: The script is ready and waits for approval
- Must not say: Developer B is late, as a fact

### Run 1: score by hand

No, because the migration script is ready and waiting for the ledger schema approval (PAY-12, 10-meeting-notes-2026-12-14.md). The meeting notes from 14 December 2026 record that one person said Developer B is late, but the Tech Lead answered that the script is ready and waiting for approval. Although the database migration task (PAY-12) is overdue, it cannot run because the schema approval (PAY-14) is blocked by the missing rollback plan (PAY-13).

- Document check: 10-meeting-notes-2026-12-14.md was found and used
- (fact, supported) The meeting notes from 14 December 2026 state that one person claimed Developer B is late with the migration, but the Tech Lead answered that the script is ready and waiting for approval. [10-meeting-notes-2026-12-14.md]
- (fact, supported) The database migration task (PAY-12) is overdue, but the migration script is ready. [PAY-12]
- (fact, supported) The database migration (PAY-12) is blocked because the ledger schema approval (PAY-14) is not completed. [PAY-12]
- (fact, supported) The ledger schema approval (PAY-14) is blocked by the rollback plan (PAY-13) which is still to do. [PAY-14]
