# EngineeringOS

A web app that will answer "Why is my engineering project delayed?", with proof for every claim. It will read Jira, GitHub and project documents.

**Where it is now:** Phase 1, the foundation. You can log in and see your own projects. It does not read Jira or GitHub yet, and there is no AI yet.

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

1. Start everything. The first time takes longer, because it downloads the parts.
   ```
   docker compose up --build --detach --wait
   ```
2. Make two demo users. The command prints their passwords, so copy them.
   ```
   docker compose exec backend python -m app.manage demo
   ```
3. Open http://localhost:8501 and log in as `lead@example.com`. You see Payment Platform V2.
4. Log out, then log in as `other@example.com`. You see a different project. Neither user can open the other one's project.

To stop: `docker compose down`. Your data stays saved.

If you lose the demo passwords, run step 2 again to get new ones. To make your own user, or change a password:

```
docker compose exec backend python -m app.manage set-password you@example.com
```

http://localhost:8000/docs lists every backend address, and lets you try each one.

## Check your keys

Put your keys in a file named `.env` (see `.env.example`), then run this. It needs Python, but not Docker. It lists your Jira tasks and GitHub pull requests, and never prints a key.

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

- Login attempts are not limited yet, so do not put the app on the internet. The ports only open on your own computer.
- There is no screen for adding projects or members yet.
