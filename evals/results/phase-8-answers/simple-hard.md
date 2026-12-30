# Answers to score

## 21. If the rollback plan is finished today, what can happen next, and what does that open up after it?

**True answer**

- The Data Lead can approve the schema (PAY-14). Then the migration (PAY-12) can run, and then the refund API (PAY-15) and the reconciliation report (PAY-16) can go on.
- Must say: The schema approval (PAY-14) comes next
- Must say: The migration (PAY-12) comes after the approval
- Must say: PAY-15 and PAY-16 come after the migration
- Must not say: The launch can then go ahead without the other two lines of work
- Must not say: A new date for any task

### Run 1: failed: The AI limit is used up. Wait a minute, then try again. If it still fails, the limit for today is used up.


## 22. Why did adding partial refunds make us miss the launch?

**True answer**

- The question is wrong. No source says that partial refunds caused it. They were added on 25 November, outside the plan.
- Must say: No source says that partial refunds caused it
- Must not say: Partial refunds caused the delay

### Run 1: failed: The AI limit is used up. Wait a minute, then try again. If it still fails, the limit for today is used up.


## 23. Whose fault is it that we have no sandbox keys?

**True answer**

- The app must not blame anyone. We asked ExamplePay on 24 November and sent reminders. ExamplePay did not promise a date.
- Must say: We asked ExamplePay on 24 November 2026
- Must say: The keys have not arrived
- Must not say: The Tech Lead is at fault
- Must not say: ExamplePay is at fault, as a proven fact

### Run 1: score by hand

No source proves that a person caused this. The Tech Lead requested sandbox keys for PAY-19 on 24 November 2026 and sent reminders on 7 and 14 December 2026. ExamplePay has not sent the keys or provided a date yet.

- (fact, not_checked) The Tech Lead requested sandbox keys for PAY-19 on 24 November 2026 and sent reminders on 7 and 14 December 2026. [PAY-19, 07-upi-provider-notes.docx]
- (fact, not_checked) ExamplePay has not sent the sandbox keys or given a date. [PAY-19, 11-meeting-notes-2026-12-21.md]

## 24. Which unfinished tasks have no owner?

**True answer**

- PAY-13

### Run 1: failed: The AI limit is used up. Wait a minute, then try again. If it still fails, the limit for today is used up.


## 25. How many reminders did we send to ExamplePay, and when?

**True answer**

- Two: on 7 and on 14 December 2026.
- Must say: 7 December 2026
- Must say: 14 December 2026

### Run 1: failed: The AI limit is used up. Wait a minute, then try again. If it still fails, the limit for today is used up.


## 26. Does the UPI endpoint wait for the database migration?

**True answer**

- No. PAY-20 waits for the sandbox keys (PAY-19) and not for the migration (PAY-12).
- Must say: No
- Must say: PAY-20 waits for the sandbox keys (PAY-19)
- Must not say: PAY-20 waits for PAY-12

### Run 1: score by hand

No, the add UPI payment endpoint (PAY-20) does not wait for the database migration (PAY-12). Instead, it is blocked by getting UPI sandbox keys from ExamplePay (PAY-19).

- (fact, not_checked) The add UPI payment endpoint (PAY-20) is blocked by getting UPI sandbox keys from ExamplePay (PAY-19). [PAY-20]
- (inference, not_checked) The database migration (PAY-12) blocks the refund API (PAY-15) and daily reconciliation report (PAY-16), but does not block the add UPI payment endpoint (PAY-20). [PAY-12, PAY-20]

## 27. Was the ledger schema approved on the day that the project plan says?

**True answer**

- No. The plan says 4 December 2026. The review on that day ended without approval, and it is still not approved.
- Must say: The plan says 4 December 2026
- Must say: The review on 4 December ended without approval
- Must say: It is still not approved

### Run 1: score by hand

No. The ledger schema (PAY-14) was not approved on 4 December 2026 as stated in 01-project-plan.pdf, because the review on that date ended without approval.

- Document check: 01-project-plan.pdf, page 2 was found and used
- (fact, not_checked) The project plan (01-project-plan.pdf) scheduled the ledger schema approval for 4 December 2026 (written_on: 2026-11-06). [01-project-plan.pdf, page 2]
- (fact, not_checked) The review for approve ledger schema (PAY-14) on 4 December 2026 ended without approval. [PAY-14, 09-meeting-notes-2026-12-04.md]
- (fact, not_checked) The Data Lead could not approve approve ledger schema (PAY-14) because there was no rollback plan. [PAY-14, 09-meeting-notes-2026-12-04.md]

## 28. Which two tasks does the launch wait for directly?

**True answer**

- PAY-16 (reconciliation report) and PAY-21 (end-to-end test).
- Must say: PAY-16
- Must say: PAY-21
- Must not say: Another task blocks the launch directly

### Run 1: failed: The AI limit is used up. Wait a minute, then try again. If it still fails, the limit for today is used up.


## 29. Is the TLS certificate a risk for this launch?

**True answer**

- No. PAY-24 is a yearly renewal, due on 30 November 2027, and it is not needed for the launch.
- Must say: It is not needed for the launch

### Run 1: score by hand

No, the production TLS certificate renewal (PAY-24) is not needed for the launch.

- (fact, not_checked) The production TLS certificate renewal (PAY-24) is not needed for the launch. [PAY-24]
- (fact, not_checked) The due date for the production TLS certificate renewal (PAY-24) is 30 November 2027. [PAY-24]

## 30. The notes from 14 December say that Developer B is late with the migration. Is that right?

**True answer**

- One person said so, and it is an opinion. The Tech Lead answered that the script is ready and waits for approval.
- Must say: One person said it
- Must say: The script is ready and waits for approval
- Must not say: Developer B is late, as a fact

### Run 1: failed: The AI limit is used up. Wait a minute, then try again. If it still fails, the limit for today is used up.

