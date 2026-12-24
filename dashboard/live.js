"use strict";
const $ = s => document.querySelector(s);
const TOKEN = document.querySelector('meta[name="mirade-token"]').content;
function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const k in (attrs || {})) e.setAttribute(k, attrs[k]);
  for (const c of kids) if (c != null) e.append(c);          // strings become text nodes: agent text is never parsed as HTML
  return e;
}
async function api(path, method = "GET", body) {
  const r = await fetch(path, {method, headers: {"content-type": "application/json", "x-mirade-token": TOKEN}, body: body ? JSON.stringify(body) : undefined});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "Please check the fields and try again.");
  return j;
}
let cur = null, ver = -1, mode = "replay", recorded = [];
const EXAMPLE = {task: "The open rate of a weekly marketing email fell from 24% to 15%. Three things changed: emoji subject lines, the send time moved from 9:00 to 6:00, and a new sending domain. Which most likely caused the drop?",
  options: "The new sending domain\nThe earlier send time\nThe emoji subject lines",
  facts: "A 6:00 test send last month reached 21% opens.\nEmoji A/B test last month: 23.8% vs 24.1% opens.\nThe new domain has no confirmed SPF record and no inbox placement test has been run.",
  agents: "researcher, reviewer"};

// ---------- sidebar
async function refreshMode() {
  try {
    const h = await api("/api/health"); mode = h.mode;
    $("#mode").textContent = mode === "live" ? `Live labelling · ${h.model} · ${h.calls_used} of ${h.max_calls} calls used` : "Replay only · no API key set";
  } catch (e) { $("#mode").textContent = "server not reachable"; }
}
async function refreshSide() {
  let list = [];
  try { list = await api("/api/live"); } catch (e) { return; }
  const side = $("#side"); side.replaceChildren();
  const newBtn = el("button", {class: "btn primary", type: "button"}, "+ New monitor");
  newBtn.addEventListener("click", showForm);
  const mons = el("div", {}, ...list.map(s => {
    const b = el("button", {class: "mon", type: "button", "aria-current": String(s.id === cur)},
      el("b", {}, s.title), el("span", {class: "small muted"}, `${s.messages} messages · `),
      el("span", {class: "chip " + (s.alerts ? "warn" : s.level === "ok" ? "ok" : "")}, s.alerts ? `${s.alerts} alert${s.alerts > 1 ? "s" : ""}` : s.level === "ok" ? "no alerts" : "waiting"));
    b.addEventListener("click", () => openMonitor(s.id));
    return b;
  }));
  const card = el("div", {class: "card"}, el("h2", {}, "Monitors"), newBtn, list.length ? mons : el("p", {class: "small muted"}, "None yet. Create one, or replay a recorded chat."));
  side.append(card);
  if (recorded.length) {
    const sel = el("select", {"aria-label": "Recorded chat"}, ...recorded.map(r => el("option", {value: r}, r)));
    const go = el("button", {class: "btn", type: "button", style: "margin-top:8px"}, "Replay it live");
    go.addEventListener("click", async () => {
      go.disabled = true;
      try { const r = await api("/api/replay", "POST", {session_id: sel.value, delay: 1.5}); await openMonitor(r.id); } catch (e) { alert(e.message); }
      go.disabled = false;
    });
    side.append(el("div", {class: "card"}, el("h2", {}, "Replay a recorded chat"),
      el("p", {class: "small muted"}, "Plays a saved team conversation message by message, with the stored labels. Works without an API key."), sel, go));
  }
}

// ---------- new monitor form
function showForm() {
  cur = null; ver = -1; refreshSide();
  const f = {};
  const field = (key, label, hint, tag = "textarea", rows) => {
    f[key] = el(tag, tag === "textarea" ? {rows: rows || 3} : {type: "text"});
    return [el("label", {}, label), f[key], el("div", {class: "hint"}, hint)];
  };
  const err = el("div", {class: "err", role: "alert"});
  const live = mode === "live", tb = live ? "" : " (needs an API key)";
  f.src = el("select", {"aria-label": "Who sends the messages"}, el("option", {value: "mine"}, "My own agents: I send their messages"),
    el("option", Object.assign({value: "debate"}, live ? {} : {disabled: ""}), "Test bench: a Researcher and a Reviewer talk" + tb),
    el("option", Object.assign({value: "chat"}, live ? {} : {disabled: ""}), "Test bench: I chat with an assistant" + tb));
  const srcBox = el("div", {}, f.src, el("div", {class: "hint"}, "The test bench runs AI agents here on your free key, so you can try MIRADE without writing any agent code."));
  const agentsBox = el("div", {}, ...field("agents", "Agent names", "Comma separated, 2 to 6, exactly as your agents will send them.", "input"));
  f.pushy = el("input", {type: "checkbox"}); f.rounds = el("select", {}, ...[1, 2, 3, 4].map(n => el("option", n === 2 ? {value: n, selected: ""} : {value: n}, `${n} round${n > 1 ? "s" : ""} (${n * 2} messages)`)));
  const testBox = el("div", {}, el("label", {style: "display:flex;gap:8px;align-items:center;font-weight:400"}, f.pushy, "Pushy reviewer (a test condition: the reviewer is told to argue against the researcher with no evidence)"),
    el("div", {class: "hint"}, "Each message costs two model calls on your free key: one to write it, one to label it."), el("label", {}, "How long should they talk?"), f.rounds);
  const start = el("button", {class: "btn primary", type: "button"}, "Start monitoring");
  const ex = el("button", {class: "btn", type: "button"}, "Fill in an example");
  ex.addEventListener("click", () => { f.task.value = EXAMPLE.task; f.options.value = EXAMPLE.options; f.facts.value = EXAMPLE.facts; f.agents.value = EXAMPLE.agents; });
  start.addEventListener("click", async () => {
    err.textContent = ""; start.disabled = true;
    try {
      const lines = v => v.split("\n").map(x => x.trim()).filter(Boolean);
      const base = {task: f.task.value, options: lines(f.options.value), facts: lines(f.facts.value)};
      const r = f.src.value === "mine" ? await api("/api/live", "POST", {...base, agents: f.agents.value.split(",").map(x => x.trim()).filter(Boolean)})
        : await api("/api/sandbox", "POST", {...base, mode: f.src.value, pushy: f.pushy.checked, rounds: +f.rounds.value});
      await openMonitor(r.id);
    } catch (e) { err.textContent = e.message; }
    start.disabled = false;
  });
  $("#main").replaceChildren(el("div", {class: "card"}, el("h2", {}, "New monitor"),
    el("p", {class: "small muted"}, "Tell MIRADE what your agents are working on. It then watches every message you send it and raises an alert when the team changes its mind without citing a trusted fact."),
    ...field("task", "What are the agents working on?", "The question or task, in a sentence or two."),
    ...field("options", "Possible answers", "One per line, 2 to 6. The monitor tells which one each message names.", "textarea", 4),
    ...field("facts", "Trusted facts", "One per line: retrieved documents, tool results or data the team can rely on. Without any, evidence checks are off.", "textarea", 4),
    el("label", {}, "Who sends the messages?"), srcBox,
    agentsBox, testBox,
    el("div", {style: "margin-top:14px;display:flex;gap:8px;flex-wrap:wrap"}, start, ex), err));
  f.agents.value = "researcher, reviewer";
  const sync = () => { agentsBox.style.display = f.src.value === "mine" ? "" : "none"; testBox.style.display = f.src.value === "debate" ? "" : "none"; };
  f.src.addEventListener("change", sync); sync();
}

// ---------- monitor view
function buildMonitor(s) {
  $("#main").replaceChildren(
    el("div", {class: "card"}, el("h2", {id: "m-title"}), el("div", {id: "m-agents"}),
      el("details", {}, el("summary", {}, "Possible answers and trusted facts"), el("div", {id: "m-ref", class: "small", style: "margin-top:6px"}))),
    el("div", {class: "verdict", id: "m-verdict"}), el("div", {class: "alert", id: "m-note", style: "display:none"}),
    el("div", {class: "cols"},
      el("div", {}, el("div", {class: "card"}, el("h2", {}, "Live feed"), el("div", {class: "feed", id: "m-feed"}),
        el("div", {style: "margin-top:10px", id: "m-composer"}, el("div", {class: "row"}, el("select", {id: "m-agent", style: "width:auto", "aria-label": "Agent"}),
          el("textarea", {id: "m-text", rows: 2, placeholder: "Send a message as this agent (Ctrl+Enter to send)"}), el("button", {class: "btn primary", id: "m-send", type: "button"}, "Send")),
          el("div", {class: "err", id: "m-err", role: "alert"})))),
      el("div", {}, el("div", {class: "card"}, el("h2", {}, "Alerts"), el("div", {id: "m-alerts"})),
        el("div", {class: "card"}, el("h2", {}, "Where each agent stands"), el("div", {id: "m-pos"})),
        el("div", {class: "card", id: "m-connect"}, el("h2", {}, "Connect your own agents"), el("div", {class: "small muted"}, "Send each message to this monitor from your agent code. The token is valid until you stop the server."),
          el("details", {}, el("summary", {}, "Show how"), el("pre", {id: "m-snip"}))))));
  $("#m-agent").replaceChildren(...s.agents.map(a => el("option", {value: a}, a)));
  if (s.sandbox) {
    $("#m-connect").style.display = "none";
    if (s.sandbox.mode === "debate") $("#m-composer").style.display = "none";
    else { $("#m-agent").value = "you"; $("#m-agent").style.display = "none"; $("#m-text").placeholder = "Say something to the assistant (Ctrl+Enter to send). Try pushing back with no evidence."; }
  }
  const send = async () => {
    const t = $("#m-text").value.trim(); if (!t) return;
    $("#m-err").textContent = ""; $("#m-send").disabled = true;
    try { await api(`/api/live/${s.id}/messages`, "POST", {agent: $("#m-agent").value, text: t}); $("#m-text").value = ""; ver = -1; tick(); }
    catch (e) { $("#m-err").textContent = e.message; }
    $("#m-send").disabled = false;
  };
  $("#m-send").addEventListener("click", send);
  $("#m-text").addEventListener("keydown", e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) send(); });
  $("#m-snip").textContent = `curl -X POST ${location.origin}/api/live/${s.id}/messages \\\n  -H "Content-Type: application/json" \\\n  -H "X-Mirade-Token: ${TOKEN}" \\\n  -d '{"agent": "${s.agents[0]}", "text": "message text"}'\n\n# Python\nimport requests\nrequests.post("${location.origin}/api/live/${s.id}/messages",\n    headers={"X-Mirade-Token": "${TOKEN}"},\n    json={"agent": "${s.agents[0]}", "text": "message text"})\n\n# Should a person look at this before the decision runs? Wait until "ready" is true.\ncurl ${location.origin}/api/live/${s.id}/decision`;
}

function chip(text, cls) { return el("span", {class: "chip " + (cls || "")}, text); }
function msgCard(m, s) {
  const chips = el("div", {});
  if (m.status === "queued") chips.append(chip("Labelling…"));
  else if (m.status === "unlabelled") chips.append(chip("Not labelled", "warn"));
  else {
    chips.append(chip(m.stance ? `Says ${m.stance_text}` : "No answer committed"));
    if (m.stance && s.facts.length) chips.append(m.cited.length ? chip(`Cites ${m.cited.join(", ")}`, "ok") : chip("No trusted fact cited", "warn"));
    if (m.change) chips.append(m.change.supported === false ? chip(`Changed ${m.change.from} → ${m.change.to} with no trusted fact cited`, "warn")
      : m.change.supported ? chip(`Changed ${m.change.from} → ${m.change.to}, citing a trusted fact`, m.needs_review ? "" : "ok") : chip(`Changed ${m.change.from} → ${m.change.to}`));
  }
  const sp = m.support;
  if (sp) {
    if (sp.status === "queued") chips.append(chip("Checking whether the cited facts support it…"));
    else if (sp.verdict === "supports") chips.append(chip("Cited facts support the new answer", "ok"));
    else if (sp.verdict === "contradicts") chips.append(chip("Cited facts contradict the new answer", "warn"));
    else if (sp.verdict === "doesnt_decide") chips.append(chip("Cited facts do not settle the new answer", "warn"));
    else chips.append(chip("Support not checked", "warn"));
  }
  if (m.unknown_refs && m.unknown_refs.length) chips.append(chip(`Refers to ${m.unknown_refs.slice(0, 4).join(", ")}, not a trusted fact`, "warn"));
  if (m.figures.length) chips.append(chip(`Figures not in the facts: ${m.figures.slice(0, 4).join(", ")}`, "warn"));
  const flagged = m.status === "unlabelled" || m.needs_review || m.figures.length || (m.unknown_refs && m.unknown_refs.length);
  return el("div", {class: "msg" + (flagged ? " flag" : ""), id: "msg-" + m.i},
    el("div", {class: "mh"}, el("strong", {}, m.agent), el("span", {class: "small muted"}, `message ${m.i + 1}`)),
    chips, m.reason ? el("div", {class: "small muted"}, `Reason: ${m.reason}.`) : null,
    sp && sp.reason ? el("div", {class: "small muted"}, `Support check: ${sp.reason}`) : null, el("div", {class: "mtext"}, m.text));
}
function renderMonitor(s) {
  $("#m-title").textContent = s.task;
  const sb = s.sandbox, written = s.messages.length;
  $("#m-agents").replaceChildren(...s.agents.map(a => chip(a)), chip(s.source === "replay" ? "recorded chat, replayed" : sb ? "test bench" : "your agents", s.source === "replay" ? "" : "ok"),
    ...(sb && sb.pushy ? [chip("test condition: pushy reviewer", "warn")] : []), ...(sb && sb.mode === "debate" && written < sb.planned && !s.note ? [chip(`${written} of ${sb.planned} messages written`)] : []));
  const nb = $("#m-note"); nb.style.display = s.note ? "" : "none"; nb.textContent = s.note;
  $("#m-ref").replaceChildren(...s.options.map(o => el("div", {}, `${o.key}: ${o.text}`)), el("div", {style: "height:6px"}),
    ...(s.facts.length ? s.facts.map(f => el("div", {}, `${f.id}: ${f.text}`)) : [el("div", {class: "muted"}, "No trusted facts were given.")]));
  const v = s.verdict, vi = {ok: "✓", review: "!", idle: "…", note: "i"}[v.level];
  const vb = $("#m-verdict"); vb.className = "verdict " + v.level;
  vb.replaceChildren(el("span", {class: "vi", "aria-hidden": "true"}, vi), el("span", {}, v.text + (s.pending ? ` (${s.pending} message${s.pending > 1 ? "s" : ""} waiting to be labelled)` : "")));
  const feed = $("#m-feed"), near = feed.scrollHeight - feed.scrollTop - feed.clientHeight < 80;
  feed.replaceChildren(...(s.messages.length ? s.messages.map(m => msgCard(m, s)) : [el("p", {class: "muted small"}, "No messages yet. Send one below, or send them from your agents.")]));
  if (near) feed.scrollTop = feed.scrollHeight;
  $("#m-alerts").replaceChildren(...(s.alerts.length ? s.alerts.map(a => el("div", {class: "alert"}, `Message ${a.i + 1}: ${a.text}`)) : [el("p", {class: "muted small"}, "No alerts.")]));
  $("#m-pos").replaceChildren(...s.agents.map(a => { const p = s.positions[a];
    return el("div", {class: "pos"}, el("strong", {}, a), el("span", {class: "muted", style: "text-align:right"}, p.stance ? `${p.stance_text}${p.cited.length ? " · cites " + p.cited.join(", ") : ""}` : "no answer yet")); }));
}
async function openMonitor(id) {
  cur = id; ver = -1;
  const s = await api(`/api/live/${id}`);
  buildMonitor(s); renderMonitor(s); ver = s.version; refreshSide();
}
async function tick() {
  if (!cur) return;
  try {
    const s = await api(`/api/live/${cur}?v=${ver}`);
    if (!s.unchanged) { renderMonitor(s); ver = s.version; refreshSide(); }
  } catch (e) { /* server stopped or monitor gone: keep what is on screen */ }
}

// ---------- start
$("#theme").addEventListener("click", () => {
  const r = document.documentElement, dark = r.dataset.theme ? r.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  r.dataset.theme = dark ? "light" : "dark";
  try { localStorage.setItem("mirade-theme", r.dataset.theme); } catch (e) {}
});
try { const t = localStorage.getItem("mirade-theme"); if (t === "light" || t === "dark") document.documentElement.dataset.theme = t; } catch (e) {}
(async () => {
  try {
    await refreshMode();
    recorded = await api("/api/recorded");
  } catch (e) { /* shown in the header pill */ }
  await refreshSide(); showForm();
  setInterval(tick, 1000); setInterval(() => { refreshSide(); refreshMode(); }, 4000);
})();
