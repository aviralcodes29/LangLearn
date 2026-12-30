import random, sqlite3
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from fastapi import Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from . import auth, db
from .lessons import LESSONS

@asynccontextmanager
async def lifespan(_):
    db.init()
    yield

app = FastAPI(title="LangLearn API", lifespan=lifespan)

class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern=r"^\w+$")
    password: str = Field(min_length=8, max_length=128)

class Answers(BaseModel):
    answers: dict[str, str]  # term -> chosen meaning

def lesson_or_404(lesson_id: str):
    if lesson_id not in LESSONS:
        raise HTTPException(404, "Lesson not found")
    return LESSONS[lesson_id]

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
def lessons(_=Depends(auth.current_user)):
    return [{"id": k, "title": v["title"], "language": v["language"]} for k, v in LESSONS.items()]

@app.get("/api/lessons/{lesson_id}")
def lesson(lesson_id: str, _=Depends(auth.current_user)):
    return lesson_or_404(lesson_id)

@app.get("/api/lessons/{lesson_id}/quiz")
def quiz(lesson_id: str, _=Depends(auth.current_user)):
    words = lesson_or_404(lesson_id)["words"]
    meanings = [w["meaning"] for w in words]
    questions = []
    for w in random.sample(words, len(words)):
        options = random.sample([m for m in meanings if m != w["meaning"]], 3) + [w["meaning"]]
        random.shuffle(options)
        questions.append({"term": w["term"], "options": options})
    return questions

@app.post("/api/lessons/{lesson_id}/submit")
def submit(lesson_id: str, body: Answers, user=Depends(auth.current_user), con=Depends(db.get_db)):
    words = lesson_or_404(lesson_id)["words"]
    wrong = [w for w in words if body.answers.get(w["term"]) != w["meaning"]]
    score = len(words) - len(wrong)
    con.execute("INSERT INTO attempts(user_id,lesson_id,score,total) VALUES(?,?,?,?)",
                (user, lesson_id, score, len(words)))
    return {"score": score, "total": len(words), "wrong": wrong}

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
    return {"streak": streak, "quizzes": len(rows), "best": best}

# Mounted last so /api routes take priority.
app.mount("/", StaticFiles(directory="static", html=True), name="static")
