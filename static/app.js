const view = document.getElementById("view");
const message = document.getElementById("message");
const logout = document.getElementById("logout");
let token = sessionStorage.getItem("token");

// Build elements with textContent, so data is never parsed as HTML.
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

async function api(path, body) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(`/api${path}`, {
    method: body ? "POST" : "GET", headers, body: body && JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) {
    if (res.status === 401 && token) signOut();
    throw new Error(typeof data.detail === "string" ? data.detail
      : "Use 3+ letters or numbers for username and 8+ characters for password.");
  }
  return data;
}

const run = (fn) => async (event) => {
  event?.preventDefault();
  message.textContent = "";
  try { await fn(event); } catch (err) { message.textContent = err.message; }
};

function signOut() {
  token = null;
  sessionStorage.removeItem("token");
  showLogin();
}

function showLogin() {
  logout.hidden = true;
  const name = el("input", { placeholder: "Username", required: true, autocomplete: "username" });
  const pass = el("input", { placeholder: "Password", type: "password", required: true });
  const form = el("form", {}, name, pass,
    el("button", { value: "login" }, "Log in"), " ",
    el("button", { value: "register" }, "Create account"));
  form.onsubmit = run(async (e) => {
    const data = await api(`/${e.submitter.value}`, { username: name.value, password: pass.value });
    token = data.token;
    sessionStorage.setItem("token", token);
    await showDashboard();
  });
  view.replaceChildren(el("h2", {}, "Learn a few words every day"), form,
    el("p", {}, "Username: 3–30 letters, numbers or underscores. Password: at least 8 characters."));
}

async function showDashboard() {
  const [stats, lessons] = await Promise.all([api("/dashboard"), api("/lessons")]);
  logout.hidden = false;
  view.replaceChildren(
    el("h2", {}, `${stats.streak}-day streak`),
    el("p", {}, `Level ${stats.level}, ${stats.xp} XP. Quizzes completed: ${stats.quizzes}`),
    el("progress", { max: 100, value: stats.xp % 100, ariaLabel: "Progress to next level" }),
    el("p", {}, stats.due
      ? el("button", { onclick: run(() => showQuiz("review")) }, `Review ${Math.min(stats.due, 10)} words`)
      : "No words to review right now."),
    el("button", { onclick: run(showWords) }, "Add or edit my words"),
    el("div", { className: "list" }, ...lessons.map((l) =>
      el("button", { onclick: run(() => showLesson(l.id)) },
        el("span", {}, `${l.language}: ${l.title}`),
        el("span", {}, l.id in stats.best ? `Best ${stats.best[l.id]}%` : "Not tried"))))
  );
}

async function showLesson(id) {
  const lesson = await api(`/lessons/${id}`);
  view.replaceChildren(
    el("h2", {}, `${lesson.language}: ${lesson.title}`),
    el("dl", {}, ...lesson.words.flatMap((w) => [el("dt", {}, w.term), el("dd", {}, w.meaning)])),
    el("button", { onclick: () => showCards(lesson, 0, false) }, "Flashcards"), " ",
    el("button", { onclick: run(() => showQuiz(id)) }, "Start quiz"), " ",
    el("button", { onclick: run(showDashboard) }, "Back"));
}

async function showWords() {
  const words = await api("/words");
  const term = el("input", { placeholder: "New word", required: true, maxLength: 60 });
  const meaning = el("input", { placeholder: "Meaning", required: true, maxLength: 60 });
  const form = el("form", {}, term, meaning, el("button", {}, "Add word"));
  form.onsubmit = run(async () => {
    await api("/words", { term: term.value, meaning: meaning.value });
    await showWords();
  });
  view.replaceChildren(el("h2", {}, "My words"), form,
    el("ul", {}, ...words.map((w) => el("li", {}, `${w.term}: ${w.meaning} `,
      el("button", { onclick: run(async () => {
        await api("/words/delete", { term: w.term });
        await showWords();
      }) }, "Delete")))),
    el("button", { onclick: run(showDashboard) }, "Back"));
}

function speak(text, language) {
  if (!window.speechSynthesis) return;
  const voice = new SpeechSynthesisUtterance(text);
  const code = { French: "fr-FR", Spanish: "es-ES" }[language];
  if (code) voice.lang = code;
  speechSynthesis.cancel();
  speechSynthesis.speak(voice);
}

function showCards(lesson, i, flipped) {
  const word = lesson.words[i];
  view.replaceChildren(
    el("p", {}, `Card ${i + 1} of ${lesson.words.length}`),
    el("button", { className: "card", onclick: () => showCards(lesson, i, !flipped) },
      flipped ? word.meaning : word.term),
    el("button", { onclick: () => speak(word.term, lesson.language) }, "Listen"), " ",
    el("button", { onclick: () => showCards(lesson, (i + 1) % lesson.words.length, false) }, "Next card"), " ",
    el("button", { onclick: run(showDashboard) }, "Done"));
}

async function showQuiz(id) {
  const path = id === "review" ? "/review" : `/lessons/${id}`;
  const questions = await api(id === "review" ? path : `${path}/quiz`);
  const form = el("form", {}, ...questions.map((q, i) =>
    el("fieldset", {}, el("legend", {}, q.term), ...q.options.map((o) =>
      el("label", {}, el("input", { type: "radio", name: `q${i}`, value: o, required: true }), o)))),
    el("button", {}, "Check answers"));
  form.onsubmit = run(async () => {
    const chosen = new FormData(form);
    const answers = Object.fromEntries(questions.map((q, i) => [q.key, chosen.get(`q${i}`)]));
    const result = await api(id === "review" ? path : `${path}/submit`, { answers });
    view.replaceChildren(
      el("h2", {}, `You scored ${result.score} of ${result.total}`),
      el("ul", {}, ...result.wrong.map((w) => el("li", {}, `${w.term} means ${w.meaning}`))),
      el("button", { onclick: run(showDashboard) }, "Back to dashboard"));
    scrollTo(0, 0);
  });
  view.replaceChildren(form);
}

logout.onclick = signOut;
token ? run(showDashboard)() : showLogin();
