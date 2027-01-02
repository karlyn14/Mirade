"use strict";
// Welcome page. Static mode keeps the plain research button that is already in the page (no server, so no form).
// With the live server it shows sign-in, account creation or "Open my monitors", depending on the server's answer.
const meta = document.querySelector('meta[name="mirade-mode"]');
if (meta && meta.content === "live") { document.getElementById("panel").style.visibility = "hidden"; init(); }

function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const k in (attrs || {})) e.setAttribute(k, attrs[k]);
  for (const c of kids) if (c != null) e.append(c);      // strings become text nodes
  return e;
}
function safeNext() {
  const n = new URLSearchParams(location.search).get("next") || "";
  return /^\/(monitor|research|example)(\/[\w.\-]*)*$/.test(n) ? n : "";
}
async function init() {
  const panel = document.getElementById("panel");
  let st = {};
  try { st = await (await fetch("/api/auth/state")).json(); } catch (e) { panel.style.visibility = ""; return; }
  const next = safeNext();
  const example = el("p", {class: "links"}, el("a", {href: "/example"}, "Try the example without signing in"));
  const local = el("p", {class: "local"}, "Your account stays on this computer.");
  const tag = el("p", {class: "tag"}, "Check whether an AI team changed its mind for a good reason.");

  if (!st.login_required || st.signed_in) {
    const go = el("a", {class: "go", href: "/monitor"}, el("span", {}, "Open my monitors"), " ", el("span", {"aria-hidden": "true"}, "→"));
    const kids = [el("h1", {}, st.signed_in ? `Welcome back, ${st.name}` : "Welcome to MIRADE"), tag, go];
    if (st.signed_in) {
      const out = el("button", {class: "go second", type: "button"}, "Sign out");
      out.addEventListener("click", async () => { await fetch("/api/auth/logout", {method: "POST"}).catch(() => {}); location.reload(); });
      kids.push(out);
    }
    kids.push(example, local);
    panel.replaceChildren(...kids); panel.style.visibility = "";
    return;
  }

  const creating = !st.has_account;
  const err = el("div", {class: "err", role: "alert"});
  const user = el("input", {id: "user", name: "username", autocomplete: "username", autocapitalize: "none", spellcheck: "false", maxlength: "32"});
  const pw = el("input", {id: "pw", name: "password", type: "password", autocomplete: creating ? "new-password" : "current-password", maxlength: "128"});
  const show = el("button", {type: "button", "aria-pressed": "false"}, "Show");
  show.addEventListener("click", () => { const on = pw.type === "password"; pw.type = on ? "text" : "password"; show.textContent = on ? "Hide" : "Show"; show.setAttribute("aria-pressed", String(on)); });
  const go = el("button", {class: "go", type: "submit"}, creating ? "Create account" : "Sign in");
  const form = el("form", {novalidate: "", autocomplete: "on"},
    el("label", {for: "user"}, "Username"), user,
    el("label", {for: "pw"}, "Password"), el("div", {class: "pw"}, pw, show),
    creating ? el("p", {class: "hint"}, "At least 10 characters. Username: letters, digits, dot, dash or underscore. This is the only account on this computer.") : null,
    err, go);
  form.addEventListener("submit", async e => {
    e.preventDefault(); err.textContent = ""; go.disabled = true; const label = go.textContent; go.textContent = creating ? "Creating…" : "Signing in…";
    try {
      const r = await fetch(creating ? "/api/auth/register" : "/api/auth/login", {method: "POST", headers: {"content-type": "application/json"},
        body: JSON.stringify({username: user.value, password: pw.value})});
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "Please check the fields and try again.");
      location.href = next || "/monitor";
    } catch (x) { err.textContent = x.message; go.disabled = false; go.textContent = label; }
  });
  const forgot = creating ? null : el("p", {class: "hint"}, "Forgot your password? Run ", el("code", {}, "py -3.11 scripts\\reset_password.py"), " in the terminal. Your monitors are kept.");
  panel.replaceChildren(el("h1", {}, creating ? "Create your account" : "Welcome back"),
    next ? el("p", {class: "tag"}, "Sign in to open that page.") : tag, form, forgot, example, local);
  panel.style.visibility = ""; user.focus();
}
