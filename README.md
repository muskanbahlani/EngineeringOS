# EngineeringOS

A web app that will answer "Why is my engineering project delayed?", with proof for every claim. It will read Jira, GitHub and project documents.

**Where it is now:** Phase 2. You can log in, open your project, and see a live dashboard from Jira and GitHub. It does not read documents yet, and there is no AI yet.

## The parts

| Folder | What it does |
|---|---|
| `backend/` | FastAPI app. Checks logins and permissions, and talks to the database. |
| `frontend/` | Streamlit app. The screens you see. It only talks to the backend. |
| `scripts/` | Small helper programs |
| `sample_data/` | The fake late project we test with |
| `evals/` | The true answers for the fake project. The app must never read this. |

The database is PostgreSQL. Docker Compose starts all the parts together.

## Start the app

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/), and it must be running. Type these commands in a terminal, in this folder.

1. Put your Jira and GitHub keys in a file named `.env` (see `.env.example`). Without them the app still starts, but the dashboard says that data is missing.
2. Start everything. The first time takes longer, because it downloads the parts.
   ```
   docker compose up --build --detach --wait
   ```
3. Make two demo users. The command prints their passwords, so copy them.
   ```
   docker compose exec backend python -m app.manage demo
   ```
4. Open http://localhost:8501 and log in as `lead@example.com`. You see Payment Platform V2. Click **Open dashboard**.
5. Log out, then log in as `other@example.com`. You see a different project. Neither user can open the other one's project.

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

## Compare with the true answers

`evals/questions.json` holds the first 10 test questions and their answers. Three of them, and the task counts, can be checked now. Start the app, then run:

```
python evals/check_facts.py
```

The other questions need the AI, which comes in the next phases.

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
- There is no screen for adding projects or members yet.
