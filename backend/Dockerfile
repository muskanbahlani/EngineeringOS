FROM python:3.13-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY alembic.ini pyproject.toml ./
COPY app ./app
# Run as a normal user, not as the all-powerful root user.
RUN useradd --no-create-home appuser
USER appuser
# Update the tables first, then start the web server.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]

# The same image plus the test tools. Only the "tests" service uses it.
FROM app AS tests
USER root
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY tests ./tests
USER appuser
CMD ["pytest", "-p", "no:cacheprovider"]
