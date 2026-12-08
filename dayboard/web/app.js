"use strict";
// dayboard front end: one state fetch per day, everything reachable from the keyboard.

const $ = (id) => document.getElementById(id);
let S = null;          // last /api/state response
let sel = 0;           // selected draft row
let busy = false;

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const hhmm = (iso) => iso.slice(11, 16);
const fmtMin = (m) => (m >= 60 ? `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, "0")}m` : `${m}m`);
const goalById = (id) => (S?.goals || []).find((g) => g.id === id);
const colorOf = (id) => goalById(id)?.color || "";

function toast(msg, ms = 2600) {
  const t = $("toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => (t.hidden = true), ms);
}

async function api(path, body) {
  const opts = body === undefined ? {} : {
    method: "POST", body: JSON.stringify(body),
    headers: { "Content-Type": "application/json", "X-Dayboard": "1" },
  };
  const r = await fetch(path, opts);
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}

async function load(date) {
  const q = date ? `?date=${date}` : "";
  try {
    S = await api(`/api/state${q}`);
  } catch (e) {
    toast(`Couldn't load: ${e.message}`);
    return;
  }
  history.replaceState(null, "", S.date === S.today ? "/" : `/?date=${S.date}`);
  render();
}

function shiftDate(iso, days) {
  const d = new Date(iso + "T12:00:00");
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

// ---------- rendering ----------

function render() {
  const d = new Date(S.date + "T12:00:00");
  $("date").textContent = d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: "numeric" })
    + (S.date === S.today ? " · today" : "");
  $("next").disabled = S.date >= S.today;
  $("todayBtn").disabled = S.date === S.today;
  renderChecks();
  renderGoals();
  renderBlocks();
  renderScreen();
  renderTodos();
  renderCommits();
  renderReport();
  renderDraft();
}

function renderChecks() {
  const checks = S.data.checks || [];
  $("checks").hidden = !checks.length;
  $("checks").innerHTML = checks.map((c) => `<div class="${c.level}">${esc(c.source)}: ${esc(c.message)}</div>`).join("");
}

function spark(values, color) {
  const w = 140, h = 26, n = values.length, max = Math.max(1, ...values);
  const bw = w / n;
  return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true">` + values.map((v, i) => {
    const bh = v ? Math.max(2, (v / max) * h) : 1;
    return `<rect x="${(i * bw + 1).toFixed(1)}" y="${(h - bh).toFixed(1)}" width="${(bw - 2).toFixed(1)}" height="${bh.toFixed(1)}" rx="1" fill="${v ? esc(color) : "#222"}"${i === n - 1 ? "" : ' opacity=".55"'}/>`;
  }).join("") + "</svg>";
}

function metricText(g) {
  const hist = S.metrics[g.id] || [];
  if (!hist.length) return g.metric === "wpm" ? "no typing test yet (w)" : g.metric === "score" ? "no mock score yet (g)" : "";
  const last = hist[hist.length - 1];
  if (last.kind === "wpm") {
    const best = Math.max(...hist.filter((x) => x.kind === "wpm").map((x) => x.value));
    return `last ${Math.round(last.value)} wpm · best ${Math.round(best)}`;
  }
  return `last mock ${last.value}%` + (hist.length > 1 ? ` · prev ${hist[hist.length - 2].value}%` : "");
}

function renderGoals() {
  const total = Object.values(S.data.goals).reduce((a, g) => a + g.minutes, 0);
  $("goalsSub").textContent = `${fmtMin(total)} toward goals · bars = last 14 days`;
  $("goals").innerHTML = S.goals.map((g) => {
    const p = S.data.goals[g.id] || {};
    const series = S.trend.map((t) => t.goals[g.id] || 0);
    series[series.length - 1] = p.minutes || 0;
    const bits = [];
    if (p.screen_minutes) bits.push(`${fmtMin(p.screen_minutes)} on screen`);
    if (p.offscreen_minutes) bits.push(`${fmtMin(p.offscreen_minutes)} away from PC`);
    if (p.logged_minutes) bits.push(`${fmtMin(p.logged_minutes)} logged`);
    const counts = [];
    if (p.blocks_planned) counts.push(`blocks ${p.blocks_done}/${p.blocks_planned}`);
    if (p.todos_total) counts.push(`todos ${p.todos_done}/${p.todos_total}`);
    if (p.commits) counts.push(`${p.commits} commit${p.commits > 1 ? "s" : ""}`);
    const m = metricText(g);
    return `<div class="goal" style="--c:${esc(g.color)}">
      <div class="name" title="${esc(g.title)}">${esc(g.title)}</div>
      <div class="big">${fmtMin(p.minutes || 0)} <small>${esc(bits.join(" · ") || "nothing yet")}</small></div>
      <div class="meta">${esc(counts.join(" · ") || " ")}</div>
      ${m ? `<div class="metric">${esc(m)}</div>` : ""}
      ${spark(series, g.color)}
    </div>`;
  }).join("");
}

const STATUS_TEXT = { done: "done", away: "away from PC", drifted: "drifted", active: "on PC", now: "now", upcoming: "upcoming" };

function renderBlocks() {
  const b = S.data.blocks || [];
  const past = b.filter((x) => !["upcoming", "now"].includes(x.status));
  const done = past.filter((x) => x.status === "done").length;
  $("planSub").textContent = b.length ? `${done}/${past.length} done so far · ${b.length} planned` : "";
  if (!b.length) {
    $("blocks").innerHTML = `<div class="empty">Nothing planned in Calendio for this day.</div>`;
    return;
  }
  $("blocks").innerHTML = b.map((x) => {
    const apps = x.status === "drifted" || x.status === "active"
      ? x.top_apps.map((a) => `${a.app} ${a.minutes}m`).join(", ") : "";
    return `<div class="block">
      <span class="time">${hhmm(x.start)}–${hhmm(x.end)}</span>
      <span class="title" style="--c:${esc(colorOf(x.goal) || "#444")}"><span class="dot"></span>${esc(x.title)}
        ${apps ? `<span class="apps">${esc(apps)}</span>` : ""}</span>
      <span class="chip ${x.status}">${STATUS_TEXT[x.status] || x.status}</span>
    </div>`;
  }).join("");
}

function renderScreen() {
  const s = S.data.screen;
  $("screenSub").textContent = s.minutes ? `${fmtMin(s.minutes)} total` : "";
  const start = parseInt(S.data.window[0].slice(11, 13), 10);
  const order = [...Array(24).keys()].map((i) => (start + i) % 24);
  const max = Math.max(1, ...s.hours);
  $("hours").innerHTML = order.map((h) => `<div class="${s.hours[h] ? "on" : ""}" style="height:${(s.hours[h] / max) * 100}%" title="${String(h).padStart(2, "0")}:00 · ${s.hours[h]} min"></div>`).join("");
  let labels = $("hours").nextElementSibling;
  if (!labels || !labels.classList.contains("hourlabels")) {
    labels = document.createElement("div");
    labels.className = "hourlabels";
    $("hours").after(labels);
  }
  labels.innerHTML = order.map((h, i) => `<span>${i % 4 === 0 ? String(h).padStart(2, "0") : ""}</span>`).join("");
  if (!s.apps.length) {
    $("apps").innerHTML = `<div class="empty">No screen time logged.</div>`;
    return;
  }
  const top = s.apps[0].minutes;
  $("apps").innerHTML = s.apps.slice(0, 9).map((a) => `<div class="app">
      <span class="label">${esc(a.app)}</span>
      <span class="bar"><i style="width:${(a.minutes / top) * 100}%"></i></span>
      <span class="n">${fmtMin(a.minutes)}</span></div>`).join("");
}

function renderTodos() {
  const t = S.data.todos;
  if (!t || !t.items.length) {
    $("todoSub").textContent = "";
    $("todos").innerHTML = `<li class="empty" style="list-style:none">No checklist for this day.</li>`;
    return;
  }
  const done = t.items.filter((i) => i.done).length;
  $("todoSub").textContent = `${done}/${t.items.length} · ${t.file}`;
  $("todos").innerHTML = t.items.map((i) => `<li class="${i.done ? "done" : ""}">${esc(i.text)}</li>`).join("");
}

function renderCommits() {
  const c = S.data.commits || [];
  $("commitSub").textContent = c.length ? `${c.length} across ${new Set(c.map((x) => x.repo)).size} repos` : "";
  $("commits").innerHTML = c.length
    ? c.slice().reverse().slice(0, 14).map((x) => `<li style="--c:${esc(colorOf(x.goal) || "#333")}"><span class="dot"></span><span class="repo">${esc(x.repo)}</span>${esc(x.subject)}</li>`).join("")
    : `<li class="empty">No commits.</li>`;
}

function md(text) {
  const out = [];
  let list = false;
  for (const raw of text.split("\n")) {
    const line = raw.trimEnd();
    const inline = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/`(.+?)`/g, "<code>$1</code>");
    const li = line.match(/^\s*[-*]\s+(.*)/);
    if (li) {
      if (!list) { out.push("<ul>"); list = true; }
      out.push(`<li>${inline(li[1])}</li>`);
      continue;
    }
    if (list) { out.push("</ul>"); list = false; }
    const h = line.match(/^(#{1,4})\s+(.*)/);
    if (h) out.push(`<h4>${inline(h[2])}</h4>`);
    else if (line.trim()) out.push(`<p>${inline(line)}</p>`);
  }
  if (list) out.push("</ul>");
  return out.join("");
}

function renderReport() {
  const r = S.report;
  const btn = $("reportBtn");
  btn.disabled = busy || S.report_running;
  btn.innerHTML = busy || S.report_running ? "Claude is writing…" : `<kbd>r</kbd> ${r?.report ? "rewrite" : "write"} report`;
  if (!r) {
    $("report").innerHTML = `<div class="empty">No report yet. It's written every night at 04:05, or press <kbd>r</kbd> now.</div>`;
    return;
  }
  const when = new Date(r.created_at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
  $("report").innerHTML = (r.report ? md(r.report) : "") +
    (r.error ? `<p class="err">Claude failed: ${esc(r.error)}</p>` : "") +
    `<div class="meta">written ${esc(when)}</div>`;
}

function renderDraft() {
  const d = S.draft;
  const tomorrow = shiftDate(S.date, 1);
  const label = new Date(tomorrow + "T12:00:00").toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "short" });
  $("draftSub").textContent = label;
  const btn = $("acceptBtn");
  if (!d || !d.plan.length) {
    btn.disabled = true;
    $("draft").innerHTML = `<li class="empty">No draft yet. Claude writes one with the report.</li>`;
    $("draftNotes").textContent = (d?.notes || []).join(" · ");
    return;
  }
  sel = Math.min(sel, d.plan.length - 1);
  const accepted = d.status === "accepted";
  btn.disabled = accepted;
  btn.innerHTML = accepted ? "added ✓" : "<kbd>a</kbd> add to Calendio";
  $("draft").innerHTML = d.plan.map((p, i) => `<li class="${i === sel && !accepted ? "sel" : ""} ${p.clash ? "clash" : ""}" data-i="${i}" title="${p.clash ? "clashes with an event already in Calendio; it won't be added" : ""}">
      <span class="time">${esc(p.start)}–${esc(p.end)}</span>
      <span style="--c:${esc(colorOf(p.goal) || "#444")}"><span class="dot"></span>${esc(p.title)}</span>
      ${goalById(p.goal) ? `<span class="chip">${esc(p.goal)}</span>` : "<span></span>"}</li>`).join("");
  const notes = [...(d.notes || [])];
  if (accepted) notes.unshift("Added to Calendio.");
  else if (d.plan.some((p) => p.clash)) notes.unshift("Struck-through blocks clash with Calendio and will be skipped.");
  $("draftNotes").textContent = notes.join(" · ");
}

// ---------- actions ----------

async function writeReport() {
  if (busy || !S) return;
  busy = true;
  renderReport();
  toast("Claude is reading your day… this takes about a minute.", 5000);
  try {
    S = await api("/api/report", { date: S.date });
    toast(S.result?.error ? "Claude failed, see the report panel." : "Report and tomorrow's draft are ready.");
  } catch (e) {
    toast(e.message);
  } finally {
    busy = false;
    render();
  }
}

async function saveDraft(plan) {
  const j = await api("/api/draft", { date: shiftDate(S.date, 1), plan });
  S.draft = j.draft;
  renderDraft();
}

async function removeSelected() {
  const d = S?.draft;
  if (!d || d.status === "accepted" || !d.plan.length) return;
  const plan = d.plan.filter((_, i) => i !== sel);
  await saveDraft(plan);
}

async function acceptDraft() {
  const d = S?.draft;
  if (!d || d.status === "accepted" || !d.plan.length) return;
  try {
    const j = await api("/api/accept", { date: shiftDate(S.date, 1) });
    S.draft = j.draft;
    renderDraft();
    const sk = j.accepted.skipped.length ? `, skipped ${j.accepted.skipped.length} clashing` : "";
    toast(`Added ${j.accepted.added} blocks to Calendio${sk}. Backup saved.`, 4000);
  } catch (e) {
    toast(e.message);
  }
}

// ---------- typing test ----------

const T = { words: [], typed: [], start: 0, timer: null, done: false, secs: 30 };

function openTyping() {
  const w = window.WORDS;
  T.words = Array.from({ length: 80 }, () => w[Math.floor(Math.random() * w.length)]);
  T.typed = [];
  T.start = 0;
  T.done = false;
  clearInterval(T.timer);
  $("typeInput").value = "";
  $("typeInput").disabled = false;
  $("typeTime").textContent = T.secs;
  $("typeResult").textContent = "";
  drawWords();
  $("typing").showModal();
  $("typeInput").focus();
}

function drawWords() {
  const cur = T.typed.length;
  const live = $("typeInput").value;
  $("typeWords").innerHTML = T.words.slice(Math.max(0, cur - 8), cur + 30).map((w, j) => {
    const i = j + Math.max(0, cur - 8);
    if (i < cur) return `<span class="${T.typed[i] === w ? "ok" : "bad"}">${esc(w)}</span>`;
    if (i === cur) return `<span class="cur${w.startsWith(live) ? "" : " bad"}">${esc(w)}</span>`;
    return `<span>${esc(w)}</span>`;
  }).join(" ");
}

function finishTyping() {
  if (T.done) return;
  T.done = true;
  clearInterval(T.timer);
  $("typeInput").disabled = true;
  let good = 0, all = 0;
  T.typed.forEach((w, i) => { all += w.length + 1; if (w === T.words[i]) good += w.length + 1; });
  const wpm = Math.round(good / 5 / (T.secs / 60));
  const acc = all ? Math.round((good / all) * 100) : 0;
  $("typeResult").textContent = `${wpm} wpm · ${acc}% accuracy · saved`;
  const goal = S.goals.find((g) => g.metric === "wpm");
  if (goal && wpm > 0) {
    api("/api/log", { date: S.today, goal: goal.id, kind: "wpm", value: wpm, note: `30s test, ${acc}% acc` })
      .then((st) => { if (S.date === S.today) { S = st; render(); } })
      .catch((e) => toast(e.message));
  }
}

$("typeInput").addEventListener("keydown", (e) => {
  if (T.done) return;
  if (!T.start && e.key.length === 1) {
    T.start = Date.now();
    T.timer = setInterval(() => {
      const left = T.secs - Math.floor((Date.now() - T.start) / 1000);
      $("typeTime").textContent = Math.max(0, left);
      if (left <= 0) finishTyping();
    }, 200);
  }
  if (e.key === " ") {
    e.preventDefault();
    const v = $("typeInput").value.trim();
    if (v) { T.typed.push(v); $("typeInput").value = ""; }
    drawWords();
  }
});
$("typeInput").addEventListener("input", drawWords);

// ---------- log modal ----------

function openLog() {
  $("logGoal").innerHTML = S.goals.map((g, i) => `<option value="${esc(g.id)}">${i + 1}. ${esc(g.title)}</option>`).join("");
  $("logValue").value = "";
  $("logNote").value = "";
  $("log").showModal();
  $("logGoal").focus();
}

$("logForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    S = await api("/api/log", { date: S.date, goal: $("logGoal").value, kind: $("logKind").value,
      value: Number($("logValue").value), note: $("logNote").value });
    $("log").close();
    render();
    toast("Logged.");
  } catch (err) {
    toast(err.message);
  }
});
$("logGoal").addEventListener("keydown", (e) => {
  const n = parseInt(e.key, 10);
  if (n >= 1 && n <= S.goals.length) { e.preventDefault(); $("logGoal").selectedIndex = n - 1; }
});

// ---------- wiring ----------

$("prev").onclick = () => load(shiftDate(S.date, -1));
$("next").onclick = () => load(shiftDate(S.date, 1));
$("todayBtn").onclick = () => load();
$("reportBtn").onclick = writeReport;
$("acceptBtn").onclick = acceptDraft;
$("typeBtn").onclick = openTyping;
$("logBtn").onclick = openLog;
$("helpBtn").onclick = () => $("help").showModal();
$("draft").addEventListener("click", (e) => {
  const li = e.target.closest("li[data-i]");
  if (li) { sel = Number(li.dataset.i); renderDraft(); }
});

document.addEventListener("keydown", (e) => {
  if (document.querySelector("dialog[open]") || e.ctrlKey || e.metaKey || e.altKey || !S) return;
  if (["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement?.tagName)) return;
  const k = e.key;
  const act = {
    h: () => load(shiftDate(S.date, -1)), ArrowLeft: () => load(shiftDate(S.date, -1)),
    l: () => S.date < S.today && load(shiftDate(S.date, 1)), ArrowRight: () => S.date < S.today && load(shiftDate(S.date, 1)),
    t: () => load(), r: writeReport, a: acceptDraft, w: openTyping, g: openLog, x: removeSelected,
    j: () => { sel = Math.min(sel + 1, (S.draft?.plan.length || 1) - 1); renderDraft(); },
    k: () => { sel = Math.max(sel - 1, 0); renderDraft(); },
    "?": () => $("help").showModal(),
  }[k];
  if (act) { e.preventDefault(); act(); }
});

// refresh the live day every 5 minutes so the dashboard can stay open on a workspace
setInterval(() => { if (S && S.date === S.today && !busy && !document.querySelector("dialog[open]")) load(); }, 5 * 60 * 1000);

load(new URLSearchParams(location.search).get("date") || undefined);
