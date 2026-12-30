# LangLearn
Vocabulary lessons and quizzes in Spanish and French, with streaks and best scores.

**Stack:** HTML, CSS, JavaScript, Python, FastAPI, SQLite, JWT

## Run locally
    python -m venv .venv
    source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    uvicorn app.main:app --reload

App: http://127.0.0.1:8000 · API docs: http://127.0.0.1:8000/docs

## Features
Flashcards with browser speech audio, quizzes, spaced review of words, XP levels and streaks.

## Test
    pip install -r requirements-dev.txt
    python -m pytest

## Deploy
Use the Dockerfile on a host that runs containers. Set `SECRET_KEY` to a long random
value, and point `DB_PATH` at a persistent disk or accounts will be lost on redeploy.
