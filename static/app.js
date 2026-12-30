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
  view.replaceChildren(el("h2", {}, "Learn a few words every day"), form);
}

async function showDashboard() {
  const [stats, lessons] = await Promise.all([api("/dashboard"), api("/lessons")]);
  logout.hidden = false;
  view.replaceChildren(
    el("h2", {}, `${stats.streak}-day streak`),
    el("p", {}, `Quizzes completed: ${stats.quizzes}`),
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
    el("button", { onclick: run(() => showQuiz(id)) }, "Start quiz"), " ",
    el("button", { onclick: run(showDashboard) }, "Back"));
}

async function showQuiz(id) {
  const questions = await api(`/lessons/${id}/quiz`);
  const form = el("form", {}, ...questions.map((q, i) =>
    el("fieldset", {}, el("legend", {}, q.term), ...q.options.map((o) =>
      el("label", {}, el("input", { type: "radio", name: `q${i}`, value: o, required: true }), o)))),
    el("button", {}, "Check answers"));
  form.onsubmit = run(async () => {
    const chosen = new FormData(form);
    const answers = Object.fromEntries(questions.map((q, i) => [q.term, chosen.get(`q${i}`)]));
    const result = await api(`/lessons/${id}/submit`, { answers });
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
