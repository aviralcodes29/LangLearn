import random, sqlite3
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from fastapi import Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated
from . import auth, db
from .lessons import LESSONS

@asynccontextmanager
async def lifespan(_):
    db.init()
    yield

app = FastAPI(title="LangLearn API", lifespan=lifespan)

GAPS = [0, 1, 3, 7, 14]  # days until the next review, by box

def today():
    return datetime.now(timezone.utc).date()

def lessons_for(con, user):
    rows = con.execute("SELECT term, meaning FROM words WHERE user_id=? ORDER BY term", (user,)).fetchall()
    mine = {"title": "My words", "language": "Custom", "words": [dict(r) for r in rows]}
    return {**LESSONS, "mine": mine} if rows else LESSONS

def question(lesson_id, word):
    # Wrong options come from the built-in lessons, so even one custom word can be quizzed.
    pool = LESSONS.get(lesson_id) or {"words": [w for l in LESSONS.values() for w in l["words"]]}
    others = sorted({w["meaning"] for w in pool["words"]} - {word["meaning"]})
    options = random.sample(others, 3) + [word["meaning"]]
    random.shuffle(options)
    return {"key": f"{lesson_id}|{word['term']}", "term": word["term"], "options": options}

def remember(con, user, lesson_id, term, correct):
    row = con.execute("SELECT box, due FROM progress WHERE user_id=? AND lesson_id=? AND term=?",
                      (user, lesson_id, term)).fetchone()
    if correct and row and row["due"] > today().isoformat():
        return  # practising early does not move a word up
    box = min((row["box"] if row else 0) + 1, len(GAPS) - 1) if correct else 0
    due = (today() + timedelta(days=GAPS[box])).isoformat()
    con.execute("INSERT OR REPLACE INTO progress VALUES(?,?,?,?,?)", (user, lesson_id, term, box, due))

def due_words(con, user):
    rows = con.execute("SELECT lesson_id, term FROM progress WHERE user_id=? AND due<=?",
                       (user, today().isoformat())).fetchall()
    lessons = lessons_for(con, user)
    return [(r["lesson_id"], w) for r in rows if r["lesson_id"] in lessons
            for w in lessons[r["lesson_id"]]["words"] if w["term"] == r["term"]]

class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern=r"^\w+$")
    password: str = Field(min_length=8, max_length=128)

class Answers(BaseModel):
    answers: dict[str, str]  # term -> chosen meaning

def lesson_or_404(con, user, lesson_id: str):
    lessons = lessons_for(con, user)
    if lesson_id not in lessons:
        raise HTTPException(404, "Lesson not found")
    return lessons[lesson_id]

@app.post("/api/register", status_code=201)
def register(body: Credentials, con=Depends(db.get_db)):
    try:
        cur = con.execute("INSERT INTO users(username,password) VALUES(?,?)",
                          (body.username.lower(), auth.hash_password(body.password)))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "That username is taken")
    return {"token": auth.make_token(cur.lastrowid)}

@app.post("/api/login")
def login(body: Credentials, con=Depends(db.get_db)):
    row = con.execute("SELECT * FROM users WHERE username=?", (body.username.lower(),)).fetchone()
    if not row or not auth.verify_password(body.password, row["password"]):
        raise HTTPException(401, "Wrong username or password")
    return {"token": auth.make_token(row["id"])}

@app.get("/api/lessons")
def lessons(user=Depends(auth.current_user), con=Depends(db.get_db)):
    return [{"id": k, "title": v["title"], "language": v["language"]}
            for k, v in lessons_for(con, user).items()]

@app.get("/api/lessons/{lesson_id}")
def lesson(lesson_id: str, user=Depends(auth.current_user), con=Depends(db.get_db)):
    return lesson_or_404(con, user, lesson_id)

@app.get("/api/lessons/{lesson_id}/quiz")
def quiz(lesson_id: str, user=Depends(auth.current_user), con=Depends(db.get_db)):
    words = lesson_or_404(con, user, lesson_id)["words"]
    return [question(lesson_id, w) for w in random.sample(words, len(words))]

@app.post("/api/lessons/{lesson_id}/submit")
def submit(lesson_id: str, body: Answers, user=Depends(auth.current_user), con=Depends(db.get_db)):
    words = lesson_or_404(con, user, lesson_id)["words"]
    wrong = []
    for w in words:
        correct = body.answers.get(f"{lesson_id}|{w['term']}") == w["meaning"]
        remember(con, user, lesson_id, w["term"], correct)
        if not correct:
            wrong.append(w)
    score = len(words) - len(wrong)
    con.execute("INSERT INTO attempts(user_id,lesson_id,score,total) VALUES(?,?,?,?)",
                (user, lesson_id, score, len(words)))
    return {"score": score, "total": len(words), "wrong": wrong}

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]

class Word(BaseModel):
    term: Text
    meaning: Text

class Term(BaseModel):
    term: str

def forget(con, user, term):
    con.execute("DELETE FROM progress WHERE user_id=? AND lesson_id='mine' AND term=?", (user, term))

@app.get("/api/words")
def my_words(user=Depends(auth.current_user), con=Depends(db.get_db)):
    return lessons_for(con, user).get("mine", {}).get("words", [])

@app.post("/api/words", status_code=201)
def add_word(body: Word, user=Depends(auth.current_user), con=Depends(db.get_db)):
    forget(con, user, body.term)  # an edited word starts over
    con.execute("INSERT OR REPLACE INTO words VALUES(?,?,?)", (user, body.term, body.meaning))
    return body

@app.post("/api/words/delete")
def delete_word(body: Term, user=Depends(auth.current_user), con=Depends(db.get_db)):
    forget(con, user, body.term)
    con.execute("DELETE FROM words WHERE user_id=? AND term=?", (user, body.term))
    return {"deleted": body.term}

@app.get("/api/review")
def review(user=Depends(auth.current_user), con=Depends(db.get_db)):
    return [question(lesson_id, w) for lesson_id, w in due_words(con, user)[:10]]

@app.post("/api/review")
def submit_review(body: Answers, user=Depends(auth.current_user), con=Depends(db.get_db)):
    score, total, wrong = 0, 0, []
    for lesson_id, w in due_words(con, user):
        key = f"{lesson_id}|{w['term']}"
        if key not in body.answers:
            continue
        correct = body.answers[key] == w["meaning"]
        remember(con, user, lesson_id, w["term"], correct)
        total += 1
        score += correct
        if not correct:
            wrong.append(w)
    if not total:
        raise HTTPException(400, "No words are due for review")
    con.execute("INSERT INTO attempts(user_id,lesson_id,score,total) VALUES(?,?,?,?)",
                (user, "review", score, total))
    return {"score": score, "total": total, "wrong": wrong}

@app.get("/api/dashboard")
def dashboard(user=Depends(auth.current_user), con=Depends(db.get_db)):
    rows = con.execute("SELECT * FROM attempts WHERE user_id=?", (user,)).fetchall()
    days = {date.fromisoformat(r["day"]) for r in rows}
    d = datetime.now(timezone.utc).date()
    if d not in days:
        d -= timedelta(days=1)  # streak survives until today ends
    streak = 0
    while d in days:
        streak, d = streak + 1, d - timedelta(days=1)
    best = {}
    for r in rows:
        pct = round(100 * r["score"] / r["total"])
        best[r["lesson_id"]] = max(pct, best.get(r["lesson_id"], 0))
    xp = 10 * sum(r["score"] for r in rows)
    return {"streak": streak, "quizzes": len(rows), "best": best, "xp": xp,
            "level": xp // 100 + 1, "due": len(due_words(con, user))}

# Mounted last so /api routes take priority.
app.mount("/", StaticFiles(directory="static", html=True), name="static")
