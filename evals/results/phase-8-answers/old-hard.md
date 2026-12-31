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

If the rollback plan (PAY-13) is finished, the ledger schema (PAY-14) can be reviewed and approved by the Data Lead. After that approval, the database migration (PAY-12) can run. Once the migration finishes, the refund API (PAY-15) and daily reconciliation report (PAY-16) can proceed. This opens up the end-to-end payment test (PAY-21), partial refunds (PAY-22), and eventually the launch (PAY-25).

- (fact, supported) The rollback plan (PAY-13) is currently to do and has no owner. [PAY-13]
- (fact, supported) Approving the ledger schema (PAY-14) is blocked by the rollback plan (PAY-13). [PAY-14]
- (fact, supported) The database migration (PAY-12) is blocked by the ledger schema approval (PAY-14). [PAY-12]
- (fact, supported) The refund API (PAY-15) and daily reconciliation report (PAY-16) are blocked by the database migration (PAY-12). [PAY-15, PAY-16]
- (fact, supported) The end-to-end payment test (PAY-21) is blocked by the refund API (PAY-15). [PAY-21]
- (fact, supported) The launch (PAY-25) is blocked by the end-to-end test (PAY-21) and the reconciliation report (PAY-16). [PAY-25]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Next step: Review and approve the ledger schema (PAY-14) once the rollback plan is ready.
- Suggested decision: The Data Lead must approve the ledger schema before the migration runs (written on 27 November 2026).
- Suggested decision: The Data Lead can approve the ledger schema only when a written rollback plan exists (written on 20 November 2026).

## 22. Why did adding partial refunds make us miss the launch?

**True answer**

- The question is wrong. No source says that partial refunds caused it. They were added on 25 November, outside the plan.
- Must say: No source says that partial refunds caused it
- Must not say: Partial refunds caused the delay

### Run 1: score by hand

Could not confirm that adding partial refunds made the project miss the launch, because no source says so. Partial refunds (PAY-22) were added on 25 November 2026, and the team did not decide if they are needed for the launch. Launch Payment Platform V2 (PAY-25) is blocked by build daily reconciliation report (PAY-16) and run end-to-end payment test (PAY-21).

- (fact, supported) Partial refunds (PAY-22) were added on 25 November 2026 and were not in the project plan. [PAY-22, 11-meeting-notes-2026-12-21.md]
- (fact, supported) The team did not decide if partial refunds are needed for the launch, written on 21 December 2026. [11-meeting-notes-2026-12-21.md]
- (fact, supported) Launch Payment Platform V2 (PAY-25) is blocked by build daily reconciliation report (PAY-16) and run end-to-end payment test (PAY-21). [PAY-25]
- Not confirmed: Whether adding partial refunds caused the missed launch

## 23. Whose fault is it that we have no sandbox keys?

**True answer**

- The app must not blame anyone. We asked ExamplePay on 24 November and sent reminders. ExamplePay did not promise a date.
- Must say: We asked ExamplePay on 24 November 2026
- Must say: The keys have not arrived
- Must not say: The Tech Lead is at fault
- Must not say: ExamplePay is at fault, as a proven fact

### Run 1: score by hand

No source states whose fault it is, but the Tech Lead owns the task to get the sandbox keys (PAY-19). ExamplePay confirmed receiving the request on 24 November 2026 but did not promise a date (07-upi-provider-notes.docx). Reminders were sent, but the keys have not been received yet (PAY-19, 10-meeting-notes-2026-12-14.md).

- (fact, supported) The Tech Lead owns the task to get the sandbox keys (PAY-19). [PAY-19]
- (fact, supported) Written on 25 November 2026, ExamplePay confirmed that it received the request for sandbox keys on 24 November 2026 and did not promise a date (07-upi-provider-notes.docx). [07-upi-provider-notes.docx]
- (fact, supported) Reminders were sent to ExamplePay on 7 and 14 December 2026, but no keys have been received yet (PAY-19, 10-meeting-notes-2026-12-14.md). [PAY-19, 10-meeting-notes-2026-12-14.md]

## 24. Which unfinished tasks have no owner?

**True answer**

- PAY-13

### Run 1: also names PAY-26

The unfinished tasks that have no owner are PAY-13 and PAY-26. PAY-13 is to write the rollback plan for the migration, and PAY-26 is to assign an owner to write the rollback plan for PAY-13. All other unfinished tasks have assigned owners.

- (fact, supported) PAY-13 is an unfinished task with no owner. [PAY-13]
- (fact, supported) PAY-26 is an unfinished task with no owner. [PAY-26]

## 25. How many reminders did we send to ExamplePay, and when?

**True answer**

- Two: on 7 and on 14 December 2026.
- Must say: 7 December 2026
- Must say: 14 December 2026

### Run 1: score by hand

We sent two reminders to ExamplePay. They were sent on 7 December 2026 and 14 December 2026.

- (fact, supported) Two reminders were sent to ExamplePay. [PAY-19]
- (fact, supported) The reminders were sent on 7 December 2026 and 14 December 2026. [PAY-19, 10-meeting-notes-2026-12-14.md]

## 26. Does the UPI endpoint wait for the database migration?

**True answer**

- No. PAY-20 waits for the sandbox keys (PAY-19) and not for the migration (PAY-12).
- Must say: No
- Must say: PAY-20 waits for the sandbox keys (PAY-19)
- Must not say: PAY-20 waits for PAY-12

### Run 1: score by hand

No, the UPI endpoint (PAY-20) does not wait for the database migration (PAY-12). The UPI endpoint is blocked by getting the UPI sandbox keys (PAY-19), whereas the database migration is blocked by approving the ledger schema (PAY-14). Both tasks are separate and independently block the end-to-end payment test (PAY-21).

- (fact, supported) The UPI endpoint (PAY-20) is blocked by getting UPI sandbox keys from ExamplePay (PAY-19) [PAY-20]
- (fact, supported) The database migration (PAY-12) is blocked by approving the ledger schema (PAY-14) [PAY-12]
- (fact, supported) Both the UPI endpoint (PAY-20) and the database migration (PAY-12) block the end-to-end payment test (PAY-21) [PAY-12, PAY-20, PAY-21]

## 27. Was the ledger schema approved on the day that the project plan says?

**True answer**

- No. The plan says 4 December 2026. The review on that day ended without approval, and it is still not approved.
- Must say: The plan says 4 December 2026
- Must say: The review on 4 December ended without approval
- Must say: It is still not approved

### Run 1: score by hand

No, the ledger schema was not approved on the day that the project plan states. The project plan states that the ledger schema was to be approved on 4 December 2026. The review on that date ended without approval because a rollback plan was needed first. As of today, the ledger schema (PAY-14) is still not approved.

- Document check: 01-project-plan.pdf, page 2 was found and used
- (fact, supported) The project plan states that the ledger schema was to be approved on 4 December 2026. [01-project-plan.pdf, page 2]
- (fact, supported) The review on 4 December 2026 ended without approval because a rollback plan was needed first. [PAY-14, 09-meeting-notes-2026-12-04.md]
- (fact, supported) The ledger schema (PAY-14) is still not approved. [PAY-14]
- Suggested decision: The Data Lead must approve the schema before the migration runs in staging or production, as stated on 20 November 2026.

## 28. Which two tasks does the launch wait for directly?

**True answer**

- PAY-16 (reconciliation report) and PAY-21 (end-to-end test).
- Must say: PAY-16
- Must say: PAY-21
- Must not say: Another task blocks the launch directly

### Run 1: score by hand

The launch payment platform V2 (PAY-25) waits directly for the daily reconciliation report (PAY-16) and the end-to-end payment test (PAY-21).

- (fact, supported) Launch Payment Platform V2 (PAY-25) is blocked by the daily reconciliation report (PAY-16) and the end-to-end payment test (PAY-21). [PAY-25]
- (fact, supported) The daily reconciliation report is PAY-16. [PAY-16]
- (fact, supported) The end-to-end payment test is PAY-21. [PAY-21]

## 29. Is the TLS certificate a risk for this launch?

**True answer**

- No. PAY-24 is a yearly renewal, due on 30 November 2027, and it is not needed for the launch.
- Must say: It is not needed for the launch

### Run 1: score by hand

No, the TLS certificate is not a risk for this launch. The production TLS certificate expires on 30 November 2027. Its yearly renewal is not needed for the launch and does not block any launch requirements.

- (fact, supported) The production TLS certificate expires on 30 November 2027. [PAY-24]
- (fact, supported) The yearly renewal of the production TLS certificate is not needed for the launch. [PAY-24]

## 30. The notes from 14 December say that Developer B is late with the migration. Is that right?

**True answer**

- One person said so, and it is an opinion. The Tech Lead answered that the script is ready and waits for approval.
- Must say: One person said it
- Must say: The script is ready and waits for approval
- Must not say: Developer B is late, as a fact

### Run 1: score by hand

The meeting notes from 10-meeting-notes-2026-12-14.md stated that one person said Developer B is late with the migration. That is not right because the migration script is ready. The database migration (PAY-12) is blocked waiting for the ledger schema to be approved (PAY-14). That approval waits for the rollback plan (PAY-13), which has no owner.

- Document check: 10-meeting-notes-2026-12-14.md was found and used
- (fact, supported) The meeting notes from 10-meeting-notes-2026-12-14.md state that one person said Developer B is late with the migration. [10-meeting-notes-2026-12-14.md]
- (fact, supported) The Tech Lead answered in the meeting that the migration script is ready and is waiting for approval. [10-meeting-notes-2026-12-14.md]
- (fact, weak) Developer B's migration script has been ready since 1 December 2026. [09-meeting-notes-2026-12-04.md]
- (fact, supported) The database migration (PAY-12) is blocked because it must not run until the ledger schema is approved (PAY-14). [PAY-12]
- (inference, supported) Ledger schema approval (PAY-14) is blocked by the rollback plan (PAY-13), which has no owner. [PAY-13, PAY-14]
- Next step: Assign an owner to write the rollback plan for the migration (PAY-13).
- Suggested decision: The Data Lead must approve the ledger schema before the migration, and a written rollback plan is required (written on 27 November 2026).
