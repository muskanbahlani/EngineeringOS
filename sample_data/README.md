# Sample data: Payment Platform V2

A made-up late project that EngineeringOS will study. All people and companies are fake.

| Folder | What is inside |
|---|---|
| `jira/tasks.csv` | 25 tasks to import into Jira |
| `documents/` | 11 short project documents. Add them with `python scripts/load_sample_documents.py`. |
| `slack/messages.md` | 4 short conversations for a Slack channel (optional) |

The true answers are in `evals/answer-sheet.md`. Never upload that file into the app.

## Put the tasks into Jira

This was done on 23 December 2026. Use these steps only if you need to do it again.

Jira may use the word "space" for a project, and "work item" for a task.

### Step 1: check the project

1. Open your project with the key `PAY`.
2. A new Jira project often has three starter tasks, PAY-1 to PAY-3, such as "Create your first tasks". That is fine. The import replaces their text with our first three tasks.
3. If it has other tasks, or had some that you deleted, do not import. Jira does not use a number again, and the numbers in our story would be wrong. Ask for help.

### Step 2: add a "Blocked" status

Jira does not include this status by default, and the import cannot create it.

1. In the left menu, click the three dots next to your project, then **Space settings**, then **Work types**.
2. Click **Task**, then **Edit workflow**.
3. In the bar at the top, choose the **In progress** category, type `Blocked` and click **Add**.
4. Click **Update workflow** and confirm.
5. Open the board and check that it has a `Blocked` column. Jira normally adds it for you.

These steps are for a "team-managed" project. If you do not see them, yours may be "company-managed", which has different steps. Ask for help with a screenshot.

### Step 3: import the file

1. Click the gear icon, then **System**, then **External System Import**, then **CSV**.
2. Upload `tasks.csv` and choose your existing Payment Platform V2 project.
3. If Jira asks for a date format, type `yyyy-MM-dd`.
4. Match the columns:

| Column in the file | Jira field |
|---|---|
| Work item key | Work item Key |
| Work item ID | Work item Id |
| Work type | Work type (or Issue type) |
| Summary | Summary |
| Status | Status |
| Due date | Due date |
| Priority | Priority |
| Labels | Labels |
| Description | Description |
| Blocks (two columns) | Link "Blocks" |

5. Tick **Map field value** for Status and Work type, then match each value to the same name.
6. Start the import and wait for the result.

If you cannot find the link type "blocks", look for **Switch to the old experience** at the top right and start this step again. If that does not work, leave both Blocks columns out and add the links by hand from the table below.

### Step 4: check the result

- Remove the Assignee from PAY-1 to PAY-3 if Jira put your name there.
- PAY-1 is "Agree project scope and launch date".
- PAY-25 is "Launch Payment Platform V2".
- There are 11 Done, 3 In Progress, 5 Blocked and 6 To Do tasks.
- PAY-12 shows "is blocked by PAY-14" and "blocks PAY-15 and PAY-16".

Each task has its owner in the description and as a label, such as `owner-developer-b`. The Assignee field stays empty, because the people are not real Jira users.

### The 12 links

| This task | blocks this task |
|---|---|
| PAY-12 Database migration | PAY-15 Build refund API |
| PAY-12 Database migration | PAY-16 Build daily reconciliation report |
| PAY-13 Write rollback plan for the migration | PAY-14 Approve ledger schema |
| PAY-14 Approve ledger schema | PAY-12 Database migration |
| PAY-15 Build refund API | PAY-21 Run end-to-end payment test |
| PAY-15 Build refund API | PAY-22 Add partial refunds |
| PAY-16 Build daily reconciliation report | PAY-25 Launch Payment Platform V2 |
| PAY-17 Build webhook receiver | PAY-18 Add webhook retry and duplicate handling |
| PAY-18 Add webhook retry and duplicate handling | PAY-21 Run end-to-end payment test |
| PAY-19 Get UPI sandbox keys from ExamplePay | PAY-20 Add UPI payment endpoint |
| PAY-20 Add UPI payment endpoint | PAY-21 Run end-to-end payment test |
| PAY-21 Run end-to-end payment test | PAY-25 Launch Payment Platform V2 |
