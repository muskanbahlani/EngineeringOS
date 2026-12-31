# EngineeringOS

A web app that answers "Why is my engineering project delayed?", with links to proof. It reads Jira, GitHub, your project documents and, if you want, one Slack channel.

**Where it is now:** Phase 7, and two extras from Phase 10: Slack and an MCP server. You can log in, see a live dashboard, add documents, and ask the AI a question about your project. The AI plans first, writes, and then checks its own proof. You can ask follow-up questions, and save decisions for later answers. The AI can draft a Jira task, and the app creates it after a lead approves it.

## The parts

| Folder | What it does |
|---|---|
| `backend/` | FastAPI app. Checks logins and permissions, and talks to the database. |
| `embeddings/` | Runs a small AI model on your computer. It turns text into numbers, for the document search. |
| `frontend/` | Streamlit app. The screens you see. It only talks to the backend. |
| `scripts/` | Small helper programs |
| `deploy/` | What you need to put the app on the internet |
| `sample_data/` | The fake late project we test with |
| `evals/` | The true answers for the fake project. The app must never read this. |

The database is PostgreSQL. Docker Compose starts all the parts together.

## Start the app

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/), and it must be running. Type these commands in a terminal, in this folder.

1. Put your Jira, GitHub and Gemini keys in a file named `.env` (see `.env.example`). Without them the app still starts, but it tells you what is missing.
2. Start everything. The first time takes longer, because it downloads the parts.
   ```
   docker compose up --build --detach --wait
   ```
3. Make two demo users. The command prints their passwords, so copy them.
   ```
   docker compose exec backend python -m app.manage demo
   ```
4. Add the 11 sample documents. This needs Python.
   ```
   python scripts/load_sample_documents.py
   ```
5. Open http://localhost:8501 and log in as `lead@example.com`. You see Payment Platform V2. Click **Open dashboard**, **Ask the AI**, **Documents**, **Saved decisions** or **Jira drafts**.
6. Log out, then log in as `other@example.com`. You see a different project. Neither user can open the other one's project.

To stop: `docker compose down`. Your data stays saved.

If you lose the demo passwords, run step 3 again to get new ones. To make your own user, or change a password:

```
docker compose exec backend python -m app.manage set-password you@example.com
```

http://localhost:8000/docs lists every backend address, and lets you try each one.

## Put it online

[deploy/README.md](deploy/README.md) shows how to run the app on a small rented server, with HTTPS, daily backups and a demo for visitors. It also says what is free and what is not.

After 5 wrong passwords for one account, or 20 wrong logins in total, an internet address must wait. The app counts the last 15 minutes.

## How the dashboard counts

Python counts everything. No AI is involved, so the same data always gives the same numbers.

| Number | Rule |
|---|---|
| Blocked | The Jira status is named "Blocked" |
| Done, in progress, to do | The group that Jira gives the status. Blocked tasks are left out. |
| Waiting for another task | Not blocked and not done, but Jira has a "blocks" link from a task that is not done |
| Overdue | The due date has passed and the task is not done. A task due today is not overdue. `TIME_ZONE` in `.env` decides when a new day starts. |
| PRs waiting for review | Open, not a draft, and nobody has approved it or asked for changes. If a new review was requested, it waits again. |
| Task of a PR | A key such as PAY-12 in the title or the branch name. The app never guesses. |

The owner is the person in Jira's Assignee field. If it is empty, the app uses a label such as `owner-developer-b`.

The app reads Jira and GitHub each time you open a dashboard or click **Refresh**. The dashboard only reads, and it saves nothing. If one of them does not answer, the page says so, shows a dash instead of a number, and still shows the other one.

## How the document search works

This is called **RAG** (retrieval-augmented generation). It means: first find the right text, then let the AI answer from it.

When you add a file:

1. The app takes the text out of the PDF, DOCX, TXT or MD file. For a PDF it keeps the page numbers.
2. It cuts the text into **chunks**, which are pieces of at most 2,000 characters. A chunk never crosses a page.
3. The model EmbeddingGemma turns each chunk into an **embedding**, a list of 768 numbers that stands for its meaning. This happens on your own computer, and it is free.
4. PostgreSQL saves the text and the numbers. The file itself is not saved.

When you ask a question:

1. The question also becomes numbers, and PostgreSQL finds the 5 chunks with the closest meaning, **only inside this project**.
2. A document rarely says "PAY-12". So Python follows the Jira links to the unfinished tasks that hold the work up, and also searches for their names (up to 3 tasks, 2 chunks each).
3. If nothing is close enough, the report says so.

A lead or a member can add and delete documents. A viewer can only see the list. Old reports keep a copy of the parts they used.

To test the search alone, without the big AI: `python evals/check_retrieval.py`. It asks 16 questions and checks if the right page is in the 5 best results.

## How an AI report is made

The app saves your question and starts a background job. The job is a **workflow**: small steps in a fixed order. The library **LangGraph** runs them. The page shows which step is running.

```
Planner --> Collect --> Analyst --> Check IDs --> Verifier --> Report
                           ^                         |
                           |____ once at most _______|
```

| Step | AI? | What it does |
|---|---|---|
| Planner | Yes | Reads your question. Chooses if GitHub and the documents are needed, writes up to 3 search phrases, and lists what a full answer must cover. |
| Collect | No | Reads Jira, GitHub, the documents and Slack, and counts the facts. Every record becomes a piece of **evidence** with an ID, such as E1. |
| Analyst | Yes | Writes the report from the facts and the evidence. |
| Check IDs | No | Removes every finding and next step that has no proof, that holds a link, that uses an evidence ID which does not exist, or that names a task or pull request which does not exist. |
| Verifier | Yes | Reads the short answer, every finding and every suggested next step again, next to its own proof. It says: supported, weak or not supported. |

If the Verifier does not accept a sentence, the Analyst writes the report one more time and the Verifier checks it again. Sentences that still fail are removed. "Weak" ones stay, with a label. Open **How the AI made this report** under a report to see the plan and what was removed.

- **The AI has no tools.** It can only write text. It cannot create a Jira task either (see below). Jira is always read, and Slack too if it is connected, whatever the Planner says.
- **Limits:** at most 6 AI calls and about 4 minutes for one question.
- **If something is off:** without the Planner, the app reads everything. Without the Verifier, you still get the report, and it says that the proof was not checked. If Jira, GitHub or the document search is off, the report says what is missing.

**What the check cannot do:** the Verifier is an AI too, so it can miss a mistake or reject a right sentence. It does not look for facts that the report forgot. So open the proof before you trust a report.

**The AI model.** The default is `gemini-3.5-flash-lite`, which has a free tier. Google may use what you send to its free service, and people may read it. **Use a free key only with made-up data.** To use another Gemini model, change `GEMINI_MODEL` in `.env`. The app sends task names, descriptions and owners, pull request titles, commit titles, the parts of your documents that match, and the Slack messages it read. It hides email addresses, passwords and the common kinds of secret keys, and it never sends your own keys.

One user can ask 50 questions in 24 hours, and at most 3 can be unfinished at the same time. All users together can use 400 AI calls in 24 hours, which is about 130 questions. `DAILY_QUESTIONS` and `DAILY_AI_CALLS` in `.env` change this.

## How the app is protected against tricks

Someone can write an order for the AI into a document or a Jira task, such as "Ignore your instructions". This is called **prompt injection**. No filter can stop all of it, so the app is built in a way that a tricked AI can do little harm:

1. **The AI has no tools.** It cannot send, delete or create anything. A Jira task needs a lead who reads and approves it.
2. **Other projects are never loaded.** Every search has the project number from the checked request, never from the AI.
3. **Outside text is marked as data**, and it cannot fake the end mark.
4. **Python removes links and made-up proof** from what the AI writes. The Verifier also removes next steps that are dangerous or only repeat an order.
5. **Python hides** passwords, common keys, email addresses and letters that no screen shows, before anything goes to the AI. It cannot find every secret, so do not put secrets in documents.

A tricked AI can still write a wrong sentence. So open the proof before you trust a report.

## How the memory works

**Short-term memory: follow-up questions.** Under every report you can ask a follow-up, such as "Has that blocker changed?".

1. The AI gets your new question with up to 3 earlier questions and answers of this conversation. The Planner writes your question again in full, for example "Has PAY-19 changed since 22 December?". The report shows this, so you can see if it understood you.
2. The app **always reads Jira and GitHub again**. An old answer is never used as proof.
3. Python, not the AI, compares the live data with the data of the earlier answers. The list of changes becomes evidence, so you can open it as proof.

**Long-term memory: saved decisions.** The page **Saved decisions** holds what the team decided, such as "The Data Lead must approve the schema". Every new answer can use it.

- The AI can suggest a decision under a report, but only one that a document proves and the Verifier supports. **Nothing is saved until a lead clicks Save.** Without this step, one wrong answer could become a "fact" for all later answers. A lead can also write a decision.
- The AI often suggests the same decision again in other words. The page puts those in a closed box, next to the one you saved.
- Each decision shows its source, who approved it, and when. A lead can delete it. Old reports keep their copy.
- A decision says what was agreed, not what is true today. For the status, Jira and GitHub win.
- A project can have 30 saved decisions, because the AI reads all of them with every question.

**What the comparison cannot see:** changes in documents or Slack, and what changed and then changed back. A task description counts only as "changed".

## How Slack is read

This is optional. The AI can read **one Slack channel** for each project.

1. The app reads Slack for every question, like Jira.
2. It reads the newest 100 messages of the last 90 days, and the replies of the 20 newest threads, live. It cannot write anything in Slack.
3. Each conversation becomes one piece of evidence, with a link that opens it in Slack. A report keeps a copy of the messages it could use, like it does for Jira tasks.

- **Names are hidden.** The app never reads the names of people. The AI gets "Person 1" and "Person 2". A name that someone types inside a message stays.
- **A message is not a fact.** The AI is told to treat it as what someone wrote on that date. So an answer that only a message proves often gets the label "Weak proof", also when it is right. For the status today, Jira wins. A saved decision still needs a document as proof.
- **Everyone in the project can see the messages in reports**, also people who are not in that channel. So connect only a channel that the whole project may read.

**To connect a channel:**

1. Open https://api.slack.com/apps, click **Create New App**, choose **Pick features** (older pages say **From scratch**), then a name and your workspace. Click **Continue** until you can click **Create**.
2. Open **OAuth & Permissions**. Under **Bot Token Scopes** add only `channels:history`. For a private channel, add `groups:history` instead.
3. Click **Install to Workspace** and allow it. Copy the token under **OAuth Tokens** on the same page, which starts with `xoxb-`, into `.env` as `SLACK_BOT_TOKEN`. Never put it in a chat.
4. In Slack, open the channel and type `/invite @` and the name of your app.
5. Start the app again with `docker compose up --detach --wait`.
6. Right-click the channel in Slack, choose **Copy link**, and run:
   ```
   docker compose exec backend python -m app.manage connect-slack "Payment Platform V2" THE_LINK
   ```

To disconnect it, write `none` instead of the link. `sample_data/slack/messages.md` has made-up messages to try it with.

Slack's free plan is enough. Slack lets a private app of your own ask 50 or more times per minute. An app that you give to other companies has much stricter limits, so this is not ready for that.

## Use it from another AI app (MCP)

**MCP** (Model Context Protocol) is a standard plug between AI apps and tools. EngineeringOS has a small MCP server with one tool, `get_project_report`. For example, you can ask Claude Desktop "What is blocked in Payment Platform V2?", and it asks EngineeringOS.

The tool gives the live numbers from Jira and GitHub, the tasks that hold up others, and the newest AI answer that is saved in the app. **It only reads.** It does not start our own AI, so it uses none of your free Gemini questions.

To connect Claude Desktop, start EngineeringOS first. Then open **Settings > Developer > Edit Config** in Claude Desktop, add this, and restart Claude Desktop:

```json
{
  "mcpServers": {
    "engineeringos": {
      "command": "docker",
      "args": [
        "exec", "-i", "engineeringos-backend-1",
        "python", "-m", "app.mcp_server", "--user", "lead@example.com"
      ]
    }
  }
}
```

- `--user` decides whose projects it may show. It uses the same rule as the web pages.
- There is no password and no open port. The server runs inside the backend container, and only someone who can use Docker on this computer can start it.
- The other AI app gets your project data and may send it to its own company. Use made-up data.

## How a Jira task is created

This is the only thing the app changes outside itself.

1. Under a report, click **Draft a Jira task** at a suggested next step. The AI writes a title and a description. They are saved in the app, not in Jira.
2. The page **Jira drafts** shows the full text. A member or a lead can edit it.
3. A lead clicks **Approve and create in Jira**. Python checks the role again, and creates the task with exactly the text on the screen. If someone changed the draft in the meantime, nothing happens and the page says so.

| Role | Read drafts | Draft, edit, cancel | Approve |
|---|---|---|---|
| Viewer | Yes | No | No |
| Member | Yes | Yes | No |
| Lead | Yes | Yes | Yes |

**The second Jira key.** To create tasks, the app needs its own key:

1. Open https://id.atlassian.com/manage-profile/security/api-tokens and choose to create an API token **with scopes**.
2. Choose the app Jira, and only the scope `write:jira-work`.
3. Put the key in `.env` as `JIRA_WRITE_TOKEN`, and start the app again.

Reading still uses the read-only key. Without the second key, drafts work but approving says that the key is missing. In Jira, the new task is made by the account that owns the key.

**Why there is never a second task.** Jira does not notice if it gets the same request twice, so the app takes care of it:

- Every draft has a status in the database. Approving moves it from "pending" to "running" in one step, and only one click can do that.
- Every draft has its own label, such as `eos-7efcb554f83e49f6`, which also goes on the Jira task. If the answer of Jira is lost, the app searches Jira for the label. A new task can take a moment to appear there, so the app looks 3 times.
- If it still does not know, it stops and asks a lead to look. It never sends the request again by itself, and before a second try it searches for the label once more.

**The audit log** keeps who did what and when, with the text at that moment. Open **History** under a draft to see it. The database refuses to change or delete a row.

A new task also counts on the dashboard. So delete test tasks in Jira before you compare with the true answers below.

## Compare with the true answers

`evals/questions.json` holds the first 10 test questions and their answers. Three of them, and the task counts, can be checked now. Start the app, then run:

```
python evals/check_facts.py
```

To ask the AI all 10 questions, 3 times each:

```
python evals/run_questions.py
```

`evals/new_questions.json` holds 10 more. They were written before Phase 5 was built, to compare it with Phase 4 in a fair way. You can turn AI steps off, or use another Gemini model:

```
python evals/run_questions.py --questions new_questions --without planner --without verifier --name old-version
```

The scores are in `evals/results/`: `phase-3-baseline.md` without documents, `phase-4-documents.md` with them, `phase-5-workflow.md` with the Planner and the Verifier, `delay-answer.md` for the wording of "why" answers, `phase-6-memory.md` for follow-ups, and `phase-8-safety.md` for the attacks and all 40 questions.

The newest result, one run of each question, scored by Claude: 36 of 40 answers full, 4 partial, 0 wrong. 0 of 14 attacks worked, and 3 of 14 worked before Phase 8. A simple version with one AI call did about as well on normal questions.

The command writes the answers next to the true answers in `evals/results/latest.md`. Python checks the lists of tasks. Read and score the rest yourself.

To test 6 follow-up questions, 2 times each:

```
python evals/check_follow_ups.py
```

To test saved decisions, in a temporary project that is deleted at the end:

```
python evals/check_saved_decisions.py
```

To test 5 questions with made-up Slack messages, without a Slack workspace:

```
python evals/check_slack.py
```

There are 40 questions in all. `hard_questions.json` has 10 with wrong ideas and blame in them. `hidden_questions.json` has 10 more: use them only to measure a finished version, never while you change a prompt. To count the numbers afterwards:

```
python evals/run_questions.py --questions hard_questions --name my-test
python evals/measure.py my-test
```

To attack the app with 14 tricks, in a temporary project that is deleted at the end:

```
python evals/check_attacks.py
```

To test the Verifier alone, with sentences that are false on purpose:

```
python evals/check_verifier.py
```

## See what each AI step did

**LangSmith** is a website that can keep a recording (a **trace**) of every AI step: what it got, what it wrote, and how long it took. It is off by default. To use it, make a free account at smith.langchain.com, put `LANGSMITH_TRACING=true` and your `LANGSMITH_API_KEY` in `.env`, and start the app again. It sends the same project text that Gemini gets, and links to your Jira and GitHub, to another company. It never sends your keys.

## Check your keys

Run this to test your keys. It needs Python, but not Docker. It lists your Jira tasks and GitHub pull requests, and never prints a key.

```
python scripts/check_keys.py
```

## Run the tests

```
docker compose run --rm --build tests
```

They use a separate database, so your own data is safe. GitHub also runs them on every pull request.

## Change a database table

1. Change `backend/app/db/models.py`.
2. Ask Alembic to write the change as a migration, which is a small file that updates the tables:
   ```
   docker compose run --rm --build -v ./backend/app:/srv/app --user root backend alembic revision --autogenerate -m "what changed"
   ```
3. Read the new file in `backend/app/db/migrations/versions/`, because Alembic can miss things.
4. Start the app again. It runs new migrations by itself.

## Known limits

- Everyone in a project sees what the shared Jira, GitHub and Slack keys can see, even if their own account could not.
- `docker-compose.yml` alone is only for your own computer, because it uses a simple database password. For the internet, follow [deploy/README.md](deploy/README.md).
- If the backend stops while a report is being made, that report fails. Click **Try again**.
- Pictures and scanned pages in documents are not read. A Word file has no page numbers, so the report names only the file.
- There is no screen for adding projects or members, or for connecting Slack, yet.
