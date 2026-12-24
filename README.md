# EngineeringOS

A web app that answers "Why is my engineering project delayed?", with links to proof. It reads Jira, GitHub and your project documents.

**Where it is now:** Phase 4, the first complete version. You can log in, see a live dashboard, add documents, and ask the AI a question about your project.

## The parts

| Folder | What it does |
|---|---|
| `backend/` | FastAPI app. Checks logins and permissions, and talks to the database. |
| `embeddings/` | Runs a small AI model on your computer. It turns text into numbers, for the document search. |
| `frontend/` | Streamlit app. The screens you see. It only talks to the backend. |
| `scripts/` | Small helper programs |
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
5. Open http://localhost:8501 and log in as `lead@example.com`. You see Payment Platform V2. Click **Open dashboard**, **Ask the AI** or **Documents**.
6. Log out, then log in as `other@example.com`. You see a different project. Neither user can open the other one's project.

To stop: `docker compose down`. Your data stays saved.

If you lose the demo passwords, run step 3 again to get new ones. To make your own user, or change a password:

```
docker compose exec backend python -m app.manage set-password you@example.com
```

http://localhost:8000/docs lists every backend address, and lets you try each one.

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

The app reads Jira and GitHub each time you open a dashboard or click **Refresh**. It only reads, and it saves nothing. If one of them does not answer, the page says so, shows a dash instead of a number, and still shows the other one.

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

1. The app saves your question and starts a background job. The page asks every 2 seconds if the report is ready.
2. Python reads Jira and GitHub live, counts the facts, and searches the documents.
3. Every task, open pull request, new commit and matching document part becomes a piece of **evidence** with an ID, such as E1.
4. The AI gets the question, the facts and the evidence. It is asked once. It has no tools, so it can only write.
5. Python checks the reply. It removes every finding and next step that has no proof, that uses an evidence ID which does not exist, or that names a task or pull request which does not exist.
6. The report, the evidence, the time and the tokens are saved, so you can open it again later.

If the reply has the wrong shape, the app asks one more time and then stops. If Jira, GitHub or the document search is off, the report says what is missing.

**What the check cannot do:** it proves that the evidence is real, not that the evidence supports the claim. The short answer has no links of its own. So open the proof before you trust a report.

**The AI model.** The default is `gemini-3.5-flash-lite`, which has a free tier. Google may use what you send to its free service, and people may read it. **Use a free key only with made-up data.** To use another Gemini model, change `GEMINI_MODEL` in `.env`. The app sends task names, descriptions and owners, pull request titles, commit titles, and the parts of your documents that match. It hides email addresses and the common kinds of secret keys, and it never sends your own keys.

One user can ask 50 questions in 24 hours. `DAILY_QUESTIONS` in `.env` changes this.

## Compare with the true answers

`evals/questions.json` holds the first 10 test questions and their answers. Three of them, and the task counts, can be checked now. Start the app, then run:

```
python evals/check_facts.py
```

To ask the AI all 10 questions, 3 times each:

```
python evals/run_questions.py
```

The scores are in `evals/results/`: `phase-3-baseline.md` without documents, and `phase-4-documents.md` with them.

The command writes the answers next to the true answers in `evals/results/latest.md`. Python checks the lists of tasks. Read and score the rest yourself.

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

- Everyone in a project sees what the shared Jira and GitHub keys can see, even if their own account could not.
- Login attempts are not limited yet, so do not put the app on the internet. The ports only open on your own computer.
- If the backend stops while a report is being made, that report fails. Click **Try again**.
- Pictures and scanned pages in documents are not read. A Word file has no page numbers, so the report names only the file.
- There is no screen for adding projects or members yet.
