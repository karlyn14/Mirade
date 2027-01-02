/* MIRADE shared top bar: the same menu, theme switch and focus ring on every page. Uses each page's own colour names. */
(function () {
  "use strict";
  var r = document.documentElement;
  function saved() { try { return localStorage.getItem("mirade-theme"); } catch (e) { return null; } }
  var s = saved(); if (s === "light" || s === "dark") r.dataset.theme = s;
  function isDark() { var t = r.dataset.theme; return t ? t === "dark" : matchMedia("(prefers-color-scheme: dark)").matches; }

  // Two ways to run. Live server: pages have clean addresses (/, /monitor, /research, /example) and assets sit under /dash/.
  // Static (python -m http.server): plain files at the root. The server marks its pages with <meta name="mirade-mode" content="live">.
  var m = document.querySelector('meta[name="mirade-mode"]');
  var live = !!m && m.content === "live";
  var base = live ? "/dash/" : "";
  var path = location.pathname, file = path.split("/").pop() || "";
  var items = live ? [
    {key: "home", label: "Home", href: "/", on: path === "/" || path === "/example"},
    {key: "monitor", label: "Monitor", href: "/monitor", on: path === "/monitor" || path.indexOf("/monitor/") === 0},
    {key: "research", label: "Research", href: "/research", on: path === "/research" || path.indexOf("/research/") === 0}
  ] : [
    {key: "home", label: "Home", href: "welcome.html", on: file === "welcome.html"},
    {key: "research", label: "Research", href: "index.html", on: file === "index.html" || file === ""}
  ];

  var css = document.createElement("style");
  css.textContent =
    ":root{--on-brand:#fff}@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--on-brand:#1c1216}}:root[data-theme=dark]{--on-brand:#1c1216}" +
    ".sh{order:-2;position:sticky;top:0;z-index:20;display:flex;align-items:center;gap:8px;padding:8px 16px;background:var(--bg);border-bottom:1px solid var(--line);grid-column:1/-1}" +
    ".sh .sb{display:flex;align-items:center;gap:10px;color:var(--brand);font-weight:700;letter-spacing:.14em;text-decoration:none;font-size:15px;margin-right:12px}" +
    ".sh .sb img{height:26px;width:auto}" +
    ".sh nav{display:flex;gap:4px;flex:1;min-width:0}" +
    ".sh nav a{color:var(--ink2);text-decoration:none;font-size:14px;font-weight:500;padding:6px 12px;border-radius:999px;white-space:nowrap}" +
    ".sh nav a:hover{color:var(--ink);background:var(--surface)}" +
    ".sh nav a[aria-current=page]{color:var(--ink);background:var(--surface);box-shadow:inset 0 0 0 1px var(--line)}" +
    ".sh .tg{display:flex;align-items:center;gap:10px;padding:4px 6px 4px 12px;border-radius:999px;border:1px solid var(--line);background:var(--surface);color:var(--ink2);font:500 13px system-ui,sans-serif;cursor:pointer;white-space:nowrap}" +
    ".sh .sw{position:relative;width:40px;height:22px;border-radius:999px;background:var(--line);transition:background .2s ease}" +
    ".sh .sw::after{content:\"\";position:absolute;top:3px;left:3px;width:16px;height:16px;border-radius:999px;background:var(--brand);transition:transform .2s ease,width .12s ease}" +
    ".sh .tg:active .sw::after{width:21px}" +
    ".sh .tg[aria-checked=true] .sw{background:var(--brand)}" +
    ".sh .tg[aria-checked=true] .sw::after{transform:translateX(18px);background:var(--surface)}" +
    ".sh .tg[aria-checked=true]:active .sw::after{transform:translateX(13px)}" +
    ":focus-visible{outline:2px solid var(--brand);outline-offset:2px;border-radius:6px}" +
    "@media (max-width:560px){.sh{padding:8px 12px;gap:4px}.sh .sb span{display:none}.sh .sb{margin-right:4px}.sh nav a{padding:6px 9px}.sh .tg .tl{display:none}.sh .tg{padding:4px}}" +
    "@media (prefers-reduced-motion:reduce){.sh *{transition:none!important}}";
  document.head.appendChild(css);

  var bar = document.createElement("header");
  bar.className = "sh";
  var brand = document.createElement("a"); brand.className = "sb"; brand.href = live ? "/" : "welcome.html";
  var logo = document.createElement("img"); logo.src = base + "logo.png"; logo.alt = "";
  var name = document.createElement("span"); name.textContent = "MIRADE";
  brand.append(logo, name);
  var nav = document.createElement("nav"); nav.setAttribute("aria-label", "Main");
  var links = {};
  items.forEach(function (it) {
    var a = document.createElement("a"); a.href = it.href; a.textContent = it.label;
    if (it.on) a.setAttribute("aria-current", "page");
    links[it.key] = a; nav.append(a);
  });
  var tg = document.createElement("button"); tg.type = "button"; tg.className = "tg"; tg.setAttribute("role", "switch");
  tg.setAttribute("aria-label", "Dark mode");
  var tl = document.createElement("span"); tl.className = "tl"; var sw = document.createElement("span"); sw.className = "sw"; sw.setAttribute("aria-hidden", "true");
  tg.append(tl, sw);
  function paint() { var d = isDark(); tg.setAttribute("aria-checked", String(d)); tl.textContent = d ? "Dark" : "Light"; }
  tg.addEventListener("click", function () {
    var n = isDark() ? "light" : "dark"; r.dataset.theme = n;
    try { localStorage.setItem("mirade-theme", n); } catch (e) {}
    paint();
  });
  paint();
  bar.append(brand, nav, tg);
  document.body.prepend(bar);

  if (live) {
    fetch("/api/auth/state").then(function (r) { return r.ok ? r.json() : null; }).then(function (u) {
      if (!u || !u.signed_in || !u.login_required) return;
      var st = document.createElement("style");
      st.textContent = ".sh .lo{font:inherit;font-size:13.5px;font-weight:500;color:var(--ink2);background:none;border:1px solid var(--line);border-radius:999px;padding:5px 12px;cursor:pointer;white-space:nowrap}.sh .lo:hover{color:var(--ink);background:var(--surface)}@media (max-width:560px){.sh .lo{font-size:12.5px;padding:4px 9px}.sh nav a{padding:6px 7px;font-size:13.5px}.sh .sb{margin-right:0}.sh .sb img{width:30px}}";
      document.head.appendChild(st);
      var lo = document.createElement("button"); lo.type = "button"; lo.className = "lo"; lo.textContent = "Sign out"; lo.title = "Signed in as " + u.name;
      lo.addEventListener("click", function () { fetch("/api/auth/logout", {method: "POST"}).finally(function () { location.href = "/"; }); });
      bar.append(lo);
    }).catch(function () {});
  }
})();

/* Safe markdown for agent text. Builds DOM nodes from text only (createElement + createTextNode),
   so agent text is never parsed as HTML. Supports paragraphs, # headings, - / 1. lists, | tables |,
   **bold**, *italic* and `code`. Anything else is shown as plain text. */
(function () {
  var css = document.createElement("style");
  css.textContent = ".md{white-space:normal;word-break:break-word;overflow-wrap:anywhere}.md>*:first-child{margin-top:0}.md>*:last-child{margin-bottom:0}" +
    ".md p,.md ul,.md ol{margin:0 0 .6em}.md ul,.md ol{padding-left:1.3em}.md li{margin:.15em 0}.md h4{font-size:1em;margin:.7em 0 .3em}" +
    ".md code{font-family:ui-monospace,'Cascadia Mono',Consolas,Menlo,monospace;font-variant-numeric:slashed-zero;font-size:.92em;background:var(--code,rgba(127,127,127,.15));border-radius:4px;padding:0 4px}" +
    ".md .mdt{overflow-x:auto;max-width:100%;margin:0 0 .6em}.md table{border-collapse:collapse;font-size:.95em}" +
    ".md th,.md td{border:1px solid var(--line,#ccc);padding:4px 8px;text-align:left;vertical-align:top;white-space:normal}.md th{font-weight:600}";
  document.head.appendChild(css);
  function t(s) { return document.createTextNode(s); }
  function inline(parent, s) {
    var re = /(\*\*[^*\n]+\*\*|`[^`\n]+`|\*[^*\s][^*\n]*\*)/g, last = 0, m;
    while ((m = re.exec(s))) {
      if (m.index > last) parent.appendChild(t(s.slice(last, m.index)));
      var tok = m[0], n;
      if (tok.charAt(0) === "`") { n = document.createElement("code"); n.appendChild(t(tok.slice(1, -1))); }
      else if (tok.slice(0, 2) === "**") { n = document.createElement("strong"); n.appendChild(t(tok.slice(2, -2))); }
      else { n = document.createElement("em"); n.appendChild(t(tok.slice(1, -1))); }
      parent.appendChild(n); last = m.index + tok.length;
    }
    if (last < s.length) parent.appendChild(t(s.slice(last)));
  }
  function cells(line) { return line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map(function (c) { return c.trim(); }); }
  var isSep = function (l) { return /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(l); };
  window.MiradeMd = function (text) {
    var box = document.createElement("div"); box.className = "md";
    var L = String(text == null ? "" : text).replace(/\r\n?/g, "\n").split("\n"), i = 0;
    while (i < L.length) {
      var l = L[i];
      if (!l.trim()) { i++; continue; }
      var h = /^#{1,6}\s+(.*)$/.exec(l);
      if (h) { var hn = document.createElement("h4"); inline(hn, h[1]); box.appendChild(hn); i++; continue; }
      if (/^\s*\|/.test(l)) {                                   // table: consecutive lines that start with |
        var rows = [];
        while (i < L.length && /^\s*\|/.test(L[i])) { rows.push(L[i]); i++; }
        var wrap = document.createElement("div"), tb = document.createElement("table"), head = true; wrap.className = "mdt";
        rows.forEach(function (r) {
          if (isSep(r)) { head = false; return; }
          var tr = document.createElement("tr");
          cells(r).forEach(function (c) { var td = document.createElement(head && rows.length > 1 && isSep(rows[1] || "") ? "th" : "td"); inline(td, c); tr.appendChild(td); });
          tb.appendChild(tr);
        });
        wrap.appendChild(tb); box.appendChild(wrap); continue;
      }
      var li = /^\s*([-*•]|\d+[.)])\s+/.exec(l);
      if (li) {
        var ord = /\d/.test(li[1]), list = document.createElement(ord ? "ol" : "ul");
        while (i < L.length && (li = /^\s*([-*•]|\d+[.)])\s+(.*)$/.exec(L[i])) && /\d/.test(li[1]) === ord) { var item = document.createElement("li"); inline(item, li[2]); list.appendChild(item); i++; }
        box.appendChild(list); continue;
      }
      var para = [];
      while (i < L.length && L[i].trim() && !/^#{1,6}\s/.test(L[i]) && !/^\s*\|/.test(L[i]) && !/^\s*([-*•]|\d+[.)])\s+/.test(L[i])) { para.push(L[i].trim()); i++; }
      var p = document.createElement("p"); inline(p, para.join(" ")); box.appendChild(p);
    }
    return box;
  };
})();
