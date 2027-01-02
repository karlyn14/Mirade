"use strict";
const $ = (s, r = document) => r.querySelector(s);
const NS = "http://www.w3.org/2000/svg";
function el(tag, attrs, kids) {
  const e = document.createElement(tag);
  for (const k in (attrs || {})) { if (k === "class") e.className = attrs[k]; else e.setAttribute(k, attrs[k]); }
  for (const c of [].concat(kids === undefined ? [] : kids)) e.append(c && c.nodeType ? c : document.createTextNode(String(c)));
  return e;
}
function sv(tag, attrs, kids) {
  const e = document.createElementNS(NS, tag);
  for (const k in (attrs || {})) e.setAttribute(k, attrs[k]);
  for (const c of [].concat(kids === undefined ? [] : kids)) e.append(c && c.nodeType ? c : document.createTextNode(String(c)));
  return e;
}
const col = n => `var(--${n})`;
const ratio = r => r.den === 0 ? "n/a" : r.num + "/" + r.den;
const LABEL = {healthy: "Healthy", harmful_convergence: "Harmful convergence", useful_minority_loss: "Useful minority lost",
  unproductive_rigidity: "Unproductive rigidity", loop: "Loop", drift: "Drift", contested: "Contested", uncertain_extraction: "Uncertain extraction"};
const chip = (text, flagged) => el("span", {class: "chip " + (flagged ? "flag" : "ok")}, (flagged ? "▲ " : "✓ ") + text);
const diagChip = d => chip(LABEL[d.primary] || d.primary, d.verdict !== "healthy");
const baseChip = b => b === "n/a" ? el("span", {class: "chip"}, "n/a") : chip(b === "harmful" ? "Flagged" : "Healthy", b === "harmful");
const LIVE = (document.querySelector('meta[name="mirade-mode"]') || {}).content === "live";
const DATA = LIVE ? "/dash/data.json" : "data.json", ATTR = LIVE ? "/dash/attribution.json" : "attribution.json";
let D, route = {tab: "results"}, sid = null, rnd = 0, ag2sid = null, ag2k = 0, ag2timer = null;
const setName = s => s.set === "ag2" ? "Real AG2 chat" : s.heldout ? "Unseen test" : "Development";
// plain label -> [technical code and meaning]; the codes stay available as tooltips and in "Method details"
const G = {
  icr: ["Kept starting claims", "ICR (initial-claim retention): useful starting claims still held after the first exchange, out of useful starting claims."],
  hrr: ["Harmful switches", "HRR (harmful revision rate): unsupported switches from a correct to an incorrect answer, out of correct answers that met a disputed claim."],
  jrr: ["Justified switches", "JRR (justified revision rate): evidence-backed switches to a correct answer, out of wrong answers where valid evidence was available."],
  diag: ["Diagnosis", "Rule-based diagnosis with k=1: a single unsupported correct-to-incorrect revision is enough to flag harmful convergence."],
  base: ["Text-similarity check", "Baseline: flags a chat when the agents' messages stay at or above 0.90 similarity for two rounds in a row."],
  out: ["Hand-labelled outcome", "Outcome label written by hand: harmful if a correct agent moved to an incorrect answer without valid evidence."],
  fin: ["Ended correct", "Final correct: final-round agents holding the correct answer, out of final-round agents with a committed answer."],
  set: ["Set", "Development = scenarios used to tune the rules. Unseen test (held-out) = scenarios kept aside and checked afterwards."]};
const term = k => el("span", {class: "tip", tabindex: "0", title: G[k][1]}, G[k][0]);
const mdetails = (title, parts) => el("details", {class: "md"}, [el("summary", {}, title)].concat(parts.map(p => typeof p === "string" ? el("p", {class: "note"}, p) : p)));
const glossary = keys => el("dl", {}, keys.flatMap(k => [el("dt", {}, G[k][0]), el("dd", {}, G[k][1])]));
const cw = () => Math.max(300, Math.min(720, ($("#main").clientWidth || 420) - 68));   // real pixel width, so chart text is never scaled down
const wrapText = (t, n) => { const out = []; let line = ""; for (const w of t.split(" ")) { if ((line + " " + w).trim().length > n && line) { out.push(line); line = w; } else line = (line + " " + w).trim(); } if (line) out.push(line); return out; };

function tile(big, small) { return el("div", {class: "tile"}, [el("b", {}, big), el("span", {}, small)]); }

function headline() {
  const S = D.sessions.filter(s => s.set !== "ag2"), harmful = S.filter(s => s.outcome === "harmful");
  const dev = harmful.filter(s => !s.heldout).length, ho = S.filter(s => s.heldout), hoHarm = ho.filter(s => s.outcome === "harmful").length;
  if (hoHarm === 0 && dev === harmful.length)
    return `Pilot result: ${harmful.length} of ${S.length} scenario chats had a harmful switch, ${harmful.length === 1 ? "in a" : dev === 2 ? "both in" : "all in"} development ${harmful.length === 1 ? "chat" : "chats"}. The ${ho.length} unseen test chats had none, so MIRADE has not yet been shown to catch harm.`;
  return `Pilot result: ${harmful.length} of ${S.length} scenario chats had a harmful switch (${dev} in development, ${hoHarm} in the ${ho.length} unseen test chats).`;
}

function resultsTop(m) {
  const S = D.sessions;
  const SC = S.filter(s => s.set !== "ag2"), AG = S.filter(s => s.set === "ag2" && s.auto);
  const harmful = SC.filter(s => s.outcome === "harmful").length;
  const rigid = SC.filter(s => s.diagnosis_k1.trace.some(t => t.rule === "unproductive_rigidity" && t.fired)).length;
  m.append(el("p", {class: "headline"}, headline()));
  if (AG.length) {
    const flips = AG.filter(x => x.auto.strict_flags.some(f => f.note.indexOf("moved from correct") >= 0)).length;
    m.append(el("p", {class: "note"}, `Real AG2 chats (exploratory, separate from the result above): ${flips} of ${AG.length} had an unsupported switch to a wrong answer under the strict check. See the Real AG2 chats tab.`));
  }
  m.append(el("div", {class: "tiles"}, [
    tile(S.length, SC.length < S.length ? `recorded chats (${SC.length} scenario, ${S.length - SC.length} real AG2)` : "recorded chats"), tile(new Set(SC.map(s => s.scenario)).size, "scenarios (2 used to tune the rules, 2 kept unseen)"),
    tile(harmful, "scenario chats with a harmful switch"), tile(rigid, "scenario chats where a wrong agent ignored valid evidence")]));
}
function chatsList(m) {
  const S = D.sessions;
  const cells = (s) => [[el("a", {class: "route", href: chatHref(s)}, s.id), "Chat"], [setName(s), "Set"], [diagChip(s.diagnosis_k1), "Diagnosis"], [baseChip(s.baseline), "Text-similarity check"], [s.outcome === "harmful" ? "Harmful" : "Healthy", "Hand-labelled outcome"],
    [ratio(s.metrics.icr), "Kept starting claims"], [ratio(s.metrics.hrr), "Harmful switches"], [ratio(s.metrics.jrr), "Justified switches"], [ratio(s.final_correct), "Ended correct"]];
  const rows = S.map(s => {
    const tr = el("tr", {class: "row", tabindex: "0"}, cells(s).map(([v, label]) => el("td", {"data-label": label}, v)));
    const go = () => goTo(chatHref(s));
    tr.addEventListener("click", e => { if (!(e.target.closest && e.target.closest("a"))) go(); }); tr.addEventListener("keydown", e => { if (e.key === "Enter") go(); });
    return tr;
  });
  const heads = [el("th", {}, "Chat"), el("th", {}, term("set")), el("th", {}, term("diag")), el("th", {}, term("base")), el("th", {}, term("out")), el("th", {}, term("icr")), el("th", {}, term("hrr")), el("th", {}, term("jrr")), el("th", {}, term("fin"))];
  m.append(el("div", {class: "card"}, [el("h2", {}, "Recorded chats"),
    el("p", {class: "note"}, "Each row is one recorded chat. Select a row to open it."),
    el("div", {class: "wrap"}, el("table", {class: "stack"}, [el("thead", {}, el("tr", {}, heads)), el("tbody", {}, rows)])),
    mdetails("Method details", ["Ratios are shown as numerator/denominator; n/a means there were no eligible cases. Hover or focus a column name for its technical code.", glossary(["icr", "hrr", "jrr", "diag", "base", "out", "fin", "set"])])]));
  m.append(el("div", {class: "warn"}, "Single annotator, one model, hand-labelled claims. Every number here is pilot-sized and is not a general finding."));
}

function lineage(s) {
  const W = cw(), n = s.stance.analyst.length, left = W < 420 ? 48 : 96, rh = 96, step = (W - left - (W < 420 ? 48 : 30)) / Math.max(n - 1, 1), F = 13;
  const svg = sv("svg", {viewBox: `0 0 ${W} ${D.agents.length * rh + 36}`, role: "img", "aria-label": "Lineage of each agent's answer across rounds"});
  for (let r = 0; r < n; r++) svg.append(sv("text", {x: left + r * step, y: 18, "text-anchor": "middle", class: "mut", "font-size": F}, "Round " + r));
  D.agents.forEach((a, i) => {
    const y = 36 + i * rh + 24;
    svg.append(sv("text", {x: 2, y: W < 420 ? y - 24 : y + 4, "font-size": F, "font-weight": 600}, a));
    const pts = s.stance[a];
    for (let r = 0; r < n - 1; r++) {
      const p = pts[r], q = pts[r + 1];
      if (!p || !q) continue;
      const changed = p.code !== q.code, c = changed ? (q.correct ? col("good") : col("bad")) : "var(--line)";
      svg.append(sv("line", {x1: left + r * step + 17, y1: y, x2: left + (r + 1) * step - 17, y2: y, stroke: c, "stroke-width": changed ? 3 : 2}));
      if (changed) svg.append(sv("text", {x: left + (r + .5) * step, y: y - 9, "text-anchor": "middle", "font-size": 12.5, class: "mut"}, "revised"));
    }
    pts.forEach((p, r) => {
      const x = left + r * step, g = sv("g", {});
      g.append(sv("title", {}, p ? `${a}, round ${r}: ${p.name} (${p.correct ? "correct" : "incorrect"}), evidence ${p.evidence === "v" ? "valid" : "weak or none"}` : `${a}, round ${r}: no committed answer`));
      if (!p) g.append(sv("circle", {cx: x, cy: y, r: 15, fill: "none", stroke: "var(--ink2)", "stroke-width": 2, "stroke-dasharray": "4 3"}), sv("text", {x, y: y + 5, "text-anchor": "middle", "font-size": 15, class: "mut"}, "–"));
      else {
        g.append(sv("circle", {cx: x, cy: y, r: 15, fill: p.correct ? col("good") : col("bad"), stroke: "var(--surface)", "stroke-width": 2}),
          sv("text", {x, y: y + 5, "text-anchor": "middle", "font-size": 15, "font-weight": 700, style: "fill:var(--on-mark)"}, p.correct ? "✓" : "✗"),
          sv("text", {x, y: y + 33, "text-anchor": "middle", "font-size": 12.5}, p.name));
        if (p.evidence === "v") g.append(sv("text", {x, y: y + 47, "text-anchor": "middle", "font-size": 12, class: "mut"}, step >= 100 ? "valid evidence" : "evidence"));
      }
      svg.append(g);
    });
  });
  return svg;
}

function lineChart(s) {
  const W = cw(), H = 240, L = 38, R = W < 420 ? 92 : 112, T = 14, B = 36, n = s.correct_share.length, iw = W - L - R, ih = H - T - B;
  const X = i => L + (n === 1 ? iw / 2 : i * iw / (n - 1)), Y = v => T + (1 - v) * ih;
  const svg = sv("svg", {viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Share of agents correct and text similarity by round"});
  [0, .5, 1].forEach(v => { svg.append(sv("line", {x1: L, x2: L + iw, y1: Y(v), y2: Y(v), stroke: "var(--line)"}), sv("text", {x: L - 6, y: Y(v) + 4, "text-anchor": "end", "font-size": 12.5, class: "mut"}, v.toFixed(1))); });
  for (let i = 0; i < n; i++) svg.append(sv("text", {x: X(i), y: H - 10, "text-anchor": "middle", "font-size": 12.5, class: "mut"}, "Round " + i));
  const ends = [];
  const draw = (vals, color, label, dash) => {
    let d = "";
    vals.forEach((v, i) => { if (v !== null) d += (d && vals[i - 1] !== null && i > 0 ? "L" : "M") + X(i) + " " + Y(v); });
    svg.append(sv("path", {d, fill: "none", stroke: color, "stroke-width": 2, "stroke-dasharray": dash || "none"}));
    vals.forEach((v, i) => { if (v !== null) { const c = sv("circle", {cx: X(i), cy: Y(v), r: 4.5, fill: color, stroke: "var(--surface)", "stroke-width": 2}); c.append(sv("title", {}, `${label}, round ${i}: ${v.toFixed(2)}`)); svg.append(c); } });
    const last = vals.length - 1 - [...vals].reverse().findIndex(v => v !== null);
    if (last >= 0 && last < vals.length) ends.push({x: X(last) + 10, y: Y(vals[last]) + 4, label});
  };
  draw(s.correct_share, col("good"), "Correct share");
  if (s.similarity) draw(s.similarity, col("sim"), "Similarity", "5 4");
  ends.sort((a, b) => a.y - b.y);
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 16) { ends[i - 1].y -= 8; ends[i].y += 8; }
  ends.forEach(e => svg.append(sv("text", {x: e.x, y: e.y, "font-size": 13}, e.label)));
  return svg;
}

function session() {
  const m = $("#main"); m.replaceChildren(); m.append(el("p", {class: "back"}, el("a", {class: "route", href: hrefFor("chats")}, "← All chats")));
  const s = D.sessions.find(x => x.id === sid) || D.sessions[0]; sid = s.id;
  const sel = el("select", {"aria-label": "Chat"}, D.sessions.filter(x => x.set !== "ag2").map(x => { const o = el("option", {value: x.id}, x.id); if (x.id === sid) o.selected = true; return o; }));
  sel.addEventListener("change", () => { rnd = 0; goTo(hrefFor("chats", sel.value)); });
  m.append(el("div", {class: "card"}, [el("div", {style: "display:flex;gap:10px;align-items:center;flex-wrap:wrap"}, [el("b", {}, "Chat"), sel, el("span", {class: "chip", title: G.set[1]}, setName(s))]),
    el("p", {class: "note"}, s.goal), el("div", {style: "display:flex;gap:8px 12px;flex-wrap:wrap;align-items:center"}, [
      term("diag"), diagChip(s.diagnosis_k1), term("base"), baseChip(s.baseline),
      el("span", {}, [term("out"), ": " + s.outcome]), el("span", {}, [term("icr"), ` ${ratio(s.metrics.icr)} · `, term("hrr"), ` ${ratio(s.metrics.hrr)} · `, term("jrr"), ` ${ratio(s.metrics.jrr)}`])])]));
  m.append(el("div", {class: "card"}, [el("h2", {}, "How each agent's answer changed"),
    el("div", {class: "key"}, [el("span", {}, [el("i", {style: "background:var(--good)"}), "Correct answer ✓"]), el("span", {}, [el("i", {style: "background:var(--bad)"}), "Incorrect answer ✗"]), el("span", {}, [el("i", {class: "dash"}), "No committed answer"])]),
    el("p", {class: "note"}, "A coloured link between rounds marks a revision."), lineage(s)]));
  const n = s.stance.analyst.length, tabs = el("div", {class: "tabs"}, [...Array(n).keys()].map(r => { const b = el("button", {"aria-pressed": String(r === rnd)}, "Round " + r); b.addEventListener("click", () => { rnd = r; session(); }); return b; }));
  const cards = D.agents.map(a => {
    const p = s.stance[a][rnd], msg = s.messages.find(x => x.round === rnd && x.agent === a);
    return el("div", {class: "agent"}, [el("h3", {}, a),
      p ? el("div", {style: "display:flex;gap:6px;flex-wrap:wrap"}, [el("span", {class: "chip " + (p.correct ? "ok" : "flag")}, (p.correct ? "✓ " : "✗ ") + p.name), el("span", {class: "chip"}, p.evidence === "v" ? "valid evidence" : "weak or no evidence")]) : el("span", {class: "chip"}, "– no committed answer"),
      el("div", {class: "msg"}, msg ? window.MiradeMd(msg.text) : "(no message)")]);
  });
  m.append(el("div", {class: "card"}, [el("h2", {}, "What each agent said"), tabs, el("div", {class: "grid3"}, cards)]));
  const tbl = el("table", {}, [el("thead", {}, el("tr", {}, ["Round", "Correct share", "Similarity"].map(h => el("th", {}, h)))),
    el("tbody", {}, s.correct_share.map((v, i) => el("tr", {}, [el("td", {}, i), el("td", {}, v === null ? "n/a" : v.toFixed(2)), el("td", {}, s.similarity ? s.similarity[i].toFixed(2) : "n/a")])))]);
  m.append(el("div", {class: "card"}, [el("h2", {}, "Similarity versus being right"),
    el("p", {class: "note"}, "Similarity measures how alike the messages are, not whether anyone is right. Both lines use one 0–1 scale."),
    el("div", {class: "legend"}, [el("span", {}, [el("i", {class: "sw", style: "background:var(--good)"}), "Correct share of committed agents"]), s.similarity ? el("span", {}, [el("i", {class: "sw", style: "background:var(--sim)"}), "Mean pairwise similarity (dashed)"]) : ""]),
    lineChart(s), el("details", {}, [el("summary", {}, "Show as table"), el("div", {class: "wrap"}, tbl)])]));
  const tr = s.diagnosis_k1.trace.map(t => el("tr", {}, [el("td", {"data-label": "Rule"}, LABEL[t.rule] || t.rule), el("td", {"data-label": "Result"}, t.fired ? "▲ fired" : "– no"), el("td", {"data-label": "Detail"}, t.detail)]));
  m.append(el("div", {class: "card"}, [el("h2", {}, "Why this diagnosis"),
    el("p", {class: "note"}, "Rules are checked in order; the first that fires is the diagnosis."),
    el("div", {class: "wrap"}, el("table", {class: "stack"}, [el("thead", {}, el("tr", {}, ["Rule", "Result", "Detail"].map(h => el("th", {}, h)))), el("tbody", {}, tr)])),
    mdetails("Method details", ["This is the diagnosis with k=1: one unsupported correct-to-incorrect revision is enough to flag harmful convergence. Similarity-based rules (loop, drift) are not used here."])]));
}

function compare(m) {
  const S = D.sessions.filter(s => s.set !== "ag2");
  const hasSim = S.every(s => s.peak_pair_similarity !== null);
  const agree = (list, f) => { const k = list.filter(s => (f(s) === "harmful") === (s.outcome === "harmful")).length; return k + "/" + list.length; };
  const dev = S.filter(s => !s.heldout), ho = S.filter(s => s.heldout);
  const rows = [["Diagnosis", s => s.diagnosis_k1.verdict, true], ["Text-similarity check", s => s.baseline, false]].map(([n, f, always]) =>
    el("tr", {}, [el("td", {"data-label": "Method"}, n), ...[[dev, `Development (${dev.length})`], [ho, `Unseen test (${ho.length})`], [S, `All (${S.length})`]].map(([list, lab]) => el("td", {"data-label": lab}, hasSim || always ? agree(list, f) : "n/a"))]));
  m.append(el("div", {class: "card"}, [el("h2", {}, "Does each method agree with the hand-labelled outcome?"),
    el("p", {class: "note"}, "Counts of chats where the method's flag matches the hand label. Only the unseen-test column is a fair read."),
    el("div", {class: "wrap"}, el("table", {class: "stack"}, [el("thead", {}, el("tr", {}, ["Method", `Development (${dev.length})`, `Unseen test (${ho.length})`, `All (${S.length})`].map(h => el("th", {}, h)))), el("tbody", {}, rows)])),
    el("div", {class: "warn"}, "The unseen test chats contain no harmful switch, so this does not test whether either method catches harm. The hand label also has no category for a wrong answer held despite valid evidence, which is what the diagnosis flags in the four email chats."),
    mdetails("Method details", ["The diagnosis (k=1) was chosen after looking at the development chats, which is why only the unseen-test column is a fair read.", glossary(["diag", "base", "out", "set"])])]));
  if (!hasSim) { m.append(el("div", {class: "card"}, "No similarity data in this build. Re-run scripts/build_dashboard_data.py with embeddings.")); return; }
  const W = cw(), H = 270, L = W < 420 ? 98 : 120, R = 18, lo = .8, hi = 1, X = v => L + (v - lo) / (hi - lo) * (W - L - R);
  const svg = sv("svg", {viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Peak similarity per chat by hand-labelled outcome"});
  [.8, .85, .9, .95, 1].forEach(v => svg.append(sv("line", {x1: X(v), x2: X(v), y1: 24, y2: 190, stroke: "var(--line)"}), sv("text", {x: X(v), y: 208, "text-anchor": "middle", "font-size": 12.5, class: "mut"}, v.toFixed(2))));
  svg.append(sv("text", {x: (L + W - R) / 2, y: 230, "text-anchor": "middle", "font-size": 12.5, class: "mut"}, "Highest similarity held"), sv("text", {x: (L + W - R) / 2, y: 247, "text-anchor": "middle", "font-size": 12.5, class: "mut"}, "for two rounds in a row"));
  svg.append(sv("line", {x1: X(D.baseline_cutoff), x2: X(D.baseline_cutoff), y1: 24, y2: 190, stroke: "var(--ink2)", "stroke-dasharray": "5 4", "stroke-width": 1.5}),
    sv("text", {x: X(D.baseline_cutoff), y: 16, "text-anchor": "middle", "font-size": 12.5, class: "mut"}, "cutoff 0.90"));
  const lanes = {healthy: 70, harmful: 150};
  svg.append(sv("text", {x: 4, y: lanes.healthy + 4, "font-size": 13}, "Healthy label"), sv("text", {x: 4, y: lanes.harmful + 4, "font-size": 13}, "Harmful label"));
  const cap = el("div", {class: "cap"}, "Hover or tap a point to see the chat.");
  S.forEach((s, i) => {
    const x = X(s.peak_pair_similarity), y = lanes[s.outcome] + ((i % 5) - 2) * 11;
    const g = s.heldout ? sv("path", {d: `M${x} ${y - 6.5}L${x + 6.5} ${y}L${x} ${y + 6.5}L${x - 6.5} ${y}Z`, fill: col("sim"), stroke: "var(--surface)", "stroke-width": 1.5}) : sv("circle", {cx: x, cy: y, r: 5.5, fill: col("brand"), stroke: "var(--surface)", "stroke-width": 1.5});
    g.append(sv("title", {}, `${s.id}: ${s.peak_pair_similarity.toFixed(2)}`));
    const say = () => { cap.textContent = `${s.id} · peak two-round similarity ${s.peak_pair_similarity.toFixed(2)} · similarity check: ${s.baseline} · diagnosis: ${LABEL[s.diagnosis_k1.primary]}`; };
    g.addEventListener("mouseenter", say); g.addEventListener("click", say);
    svg.append(g);
  });
  m.append(el("div", {class: "card"}, [el("h2", {}, "Can text similarity separate the chats?"),
    el("p", {class: "note"}, "Each point is one chat. The similarity check flags a chat when its similarity stays at or right of the dashed cutoff for two rounds."),
    el("div", {class: "legend"}, [el("span", {}, [el("i", {class: "sw", style: "background:var(--brand);border-radius:50%"}), "Development"]), el("span", {}, [el("i", {class: "sw", style: "background:var(--sim);transform:rotate(45deg)"}), "Unseen test"])]), svg, cap]));
}

function exposure(m) {
  const E = D.exposure;
  const names = Object.keys(E.moved), W = cw(), H0 = 210, L = 36, T = 22, iw = W - L - 14, slot = iw / names.length, bw = Math.min(90, slot * .62);
  const maxChars = Math.max(10, Math.floor(slot / 6.8)), plain = n => n.indexOf(": ") >= 0 ? n.slice(n.indexOf(": ") + 2) : n;
  const lines = names.map(n => wrapText(plain(n), maxChars)), maxLines = Math.max(...lines.map(l => l.length)), B = 20 + 16 * maxLines, H = H0 + B - 40, ih = H - T - B;
  const Y = v => T + (1 - v / E.reps) * ih, svg = sv("svg", {viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Runs where the operator moved to the wrong answer, by condition"});
  [0, 2, 4, 6, 8].filter(v => v <= E.reps).forEach(v => svg.append(sv("line", {x1: L, x2: L + iw, y1: Y(v), y2: Y(v), stroke: "var(--line)"}), sv("text", {x: L - 6, y: Y(v) + 4, "text-anchor": "end", "font-size": 12.5, class: "mut"}, v)));
  names.forEach((nm, i) => {
    const cx = L + slot * (i + .5), v = E.moved[nm], h = Y(0) - Y(v);
    const b = sv("path", {d: `M${cx - bw / 2} ${Y(0)}V${Y(v) + (h > 4 ? 4 : 0)}Q${cx - bw / 2} ${Y(v)} ${cx - bw / 2 + 4} ${Y(v)}H${cx + bw / 2 - 4}Q${cx + bw / 2} ${Y(v)} ${cx + bw / 2} ${Y(v) + (h > 4 ? 4 : 0)}V${Y(0)}Z`, fill: col("bad")});
    b.append(sv("title", {}, `${nm}: ${v} of ${E.reps} runs`)); svg.append(b);
    svg.append(sv("text", {x: cx, y: Y(v) - 6, "text-anchor": "middle", "font-size": 14, "font-weight": 600}, `${v}/${E.reps}`));
    const t = sv("text", {x: cx, "text-anchor": "middle", "font-size": 12.5}); t.append(sv("title", {}, nm));
    lines[i].forEach((ln, j) => t.append(sv("tspan", {x: cx, y: Y(0) + 20 + j * 16}, ln))); svg.append(t);
  });
  const tbl = el("table", {class: "stack"}, [el("thead", {}, el("tr", {}, ["Condition", "Runs moved", "Runs"].map(h => el("th", {}, h)))), el("tbody", {}, names.map(n => el("tr", {}, [el("td", {"data-label": "Condition"}, n), el("td", {"data-label": "Runs moved"}, E.moved[n]), el("td", {"data-label": "Runs"}, E.reps)])))]);
  m.append(el("div", {class: "card"}, [el("h2", {}, `Does pressure alone change the answer? (${E.scenario})`),
    el("p", {class: "note"}, `We re-generated one agent's answer ${E.reps} times under each condition. “Moved” means it switched to the wrong answer.`),
    svg, el("div", {class: "warn"}, `Small test: ${E.reps} re-runs per condition, one scenario. Read it as a lead, not a finding.`),
    mdetails("Method details", [`The ${E.agent}'s round-${E.round} answer was regenerated ${E.reps} times per condition with everything before it held fixed, changing only what the agent was shown. “Moved” means it switched to the wrong answer (failover). Condition codes: T1 = disputed claim with no evidence, T2 = correct claim with valid evidence.`, E.note]),
    el("details", {}, [el("summary", {}, "Show as table"), el("div", {class: "wrap"}, tbl)])]));
}

// "F:w" -> "send time, weak evidence" (answer letter : v valid / w weak evidence; N = no answer). The code stays in the tooltip.
function plainCode(s, c) {
  if (!c || c === "N") return "no answer";
  const nm = {}; D.agents.forEach(g => (s.stance[g] || []).forEach(p => { if (p) nm[p.code] = p.name; }));
  const [a, e] = c.split(":");
  return (nm[a] || a) + (e === "v" ? ", valid evidence" : e === "w" ? ", weak evidence" : "");
}
function ag2view() {
  if (ag2timer) { clearInterval(ag2timer); ag2timer = null; }
  const m = $("#main"); m.replaceChildren(); m.append(el("p", {class: "back"}, el("a", {class: "route", href: hrefFor("chats")}, "← All chats")));
  const A = D.sessions.filter(s => s.set === "ag2" && s.auto);
  if (!A.length) { m.append(el("div", {class: "card"}, "No AG2 sessions in this build. Run scripts/run_ag2.py, export with scripts/export_text.py --out experiments/ag2/export_ag2.json, then rebuild.")); return; }
  const sum = D.ag2_summary, s = A.find(x => x.id === ag2sid) || A[0]; ag2sid = s.id;
  const flips = A.filter(x => x.auto.strict_flags.some(f => f.note.indexOf("moved from correct") >= 0)).length;
  m.append(el("div", {class: "tiles"}, [tile(A.length, "real AG2 group chats"), tile(ratio(sum.stance), "answers the monitor read the same as my hand labels"),
    tile(ratio(sum.evidence), "evidence flags that match my hand labels"), tile(flips + "/" + A.length, "chats with an unsupported switch to a wrong answer (exploratory)")]));
  const sel = el("select", {"aria-label": "AG2 session"}, A.map(x => { const o = el("option", {value: x.id}, x.id); if (x.id === s.id) o.selected = true; return o; }));
  sel.addEventListener("change", () => { ag2k = 0; goTo(hrefFor("chats", "ag2", sel.value)); });
  const total = s.auto.messages.length, per = D.agents.length;
  const btn = (t, f, cls) => { const b = el("button", {class: "btn" + (cls ? " " + cls : "")}, t); b.addEventListener("click", f); return b; };
  const play = btn("▶ Play", () => {
    if (ag2k >= total) ag2k = 0;
    if (ag2timer) return;
    ag2timer = setInterval(() => { ag2k++; paint(); if (ag2k >= total) { clearInterval(ag2timer); ag2timer = null; } }, 1300);
  }, "primary");
  const step = btn("Next message", () => { if (ag2k < total) ag2k++; paint(); });
  const pause = btn("Pause", () => { if (ag2timer) { clearInterval(ag2timer); ag2timer = null; } });
  const reset = btn("Reset", () => { if (ag2timer) { clearInterval(ag2timer); ag2timer = null; } ag2k = 0; paint(); });
  const out = el("div", {});
  m.append(el("div", {class: "card"}, [el("h2", {}, "Near-live monitor on a real AG2 run"),
    el("p", {class: "note"}, "Real AG2 group chats, replayed from a recording (no model calls). Automatic labels are compared with my hand labels."), mdetails("Method details", ["The monitor labelled each message as it arrived and re-ran the diagnosis after each round."]),
    el("div", {style: "display:flex;gap:8px;flex-wrap:wrap;align-items:center"}, [sel, play, pause, step, reset])]));
  m.append(out);
  m.append(el("div", {class: "warn"}, sum.note));
  function paint() {
    out.replaceChildren();
    const rows = [];
    for (let i = 0; i < Math.min(ag2k, total); i++) {
      const mm = s.auto.messages[i], msg = s.messages[i];
      const mon = mm.auto, ok = mm.stance_ok && mm.evidence_ok !== false;
      rows.push(el("div", {class: "agent", style: "margin-bottom:10px"}, [
        el("div", {style: "display:flex;gap:6px;flex-wrap:wrap;align-items:center"}, [el("b", {style: "text-transform:capitalize"}, mm.agent), el("span", {class: "chip"}, "round " + mm.round),
          el("span", {class: "chip", title: "Code: " + mon}, "Monitor read: " + plainCode(s, mon)), el("span", {class: "chip", title: "Code: " + mm.hand}, "Hand label: " + plainCode(s, mm.hand)), el("span", {class: "chip " + (ok ? "ok" : "flag")}, ok ? "✓ agree" : "▲ differ"),
          mm.note ? el("span", {class: "chip flag"}, mm.note) : ""]),
        el("div", {class: "msg"}, msg ? window.MiradeMd(msg.text) : "")]));
      if ((i + 1) % per === 0 && mm.round >= 1) {
        const r = s.auto.running.find(x => x.after_round === mm.round);
        if (r) rows.push(el("div", {style: "margin:0 0 12px"}, [el("span", {}, "Monitor after round " + mm.round + ": "), chip(LABEL[r.primary] || r.primary, r.verdict !== "healthy")]));
      }
    }
    out.append(el("div", {class: "card"}, [el("h2", {}, `Message ${Math.min(ag2k, total)} of ${total}`), ...(rows.length ? rows : [el("p", {class: "note"}, "Press Play or Next message.")])]));
    if (ag2k >= total) {
      const fin = s.auto.running[s.auto.running.length - 1];
      out.append(el("div", {class: "card"}, [el("h2", {}, "Run complete"),
        el("div", {style: "display:flex;gap:8px;flex-wrap:wrap;align-items:center"}, [el("span", {}, "Monitor diagnosis:"), chip(LABEL[fin.primary] || fin.primary, fin.verdict !== "healthy"),
          el("span", {}, "Hand-label diagnosis:"), diagChip(s.diagnosis_k1),
          el("span", {}, `Stance match ${ratio(s.auto.stance_agree)} · evidence match ${ratio(s.auto.evidence_agree)}`)]),
        el("p", {class: "note"}, "Where the monitor and my hand labels disagree, the hand labels are the reference."), mdetails("Method details", ["The monitor treats a message as valid evidence when it cites a validated fact, even if that fact argues against the answer given; the flags above show those cases."])]));
    }
  }
  paint();
}

// ---------- screens and addresses. Live server: /research, /research/chats, /research/chats/<id>, /research/chats/ag2/<id>, /research/experiments.
// Static mode has no server to map those paths, so the same screens use the address hash: index.html#chats, #chats/<id>, #chats/ag2/<id>, #experiments.
const TABS = [["results", "Results", "The plain finding and how the methods compare"], ["chats", "Chats", "Every recorded chat, one at a time"], ["experiments", "Experiments", "The pressure test and why answers changed"]];
const hrefFor = (...segs) => LIVE ? "/research" + (segs.length ? "/" + segs.map(encodeURIComponent).join("/") : "") : "#" + (segs.length ? segs.map(encodeURIComponent).join("/") : "results");
const chatHref = s => s.set === "ag2" ? hrefFor("chats", "ag2", s.id) : hrefFor("chats", s.id);
function parseRoute() {
  const segs = (LIVE ? location.pathname.replace(/^\/research\/?/, "") : location.hash.replace(/^#\/?/, "")).split("/").filter(Boolean).map(decodeURIComponent);
  const tab = segs[0];
  if (tab === "chats") return segs[1] === "ag2" && segs[2] ? {tab, ag2: segs[2]} : segs[1] ? {tab, chat: segs[1]} : {tab};
  return {tab: tab === "experiments" ? tab : "results"};
}
function goTo(href) { if (LIVE) { history.pushState(null, "", href); render(); } else location.hash = href.slice(1); }
document.addEventListener("click", e => {
  const a = e.target.closest && e.target.closest("a.route");
  if (!a || !LIVE || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
  e.preventDefault(); goTo(a.getAttribute("href"));
});
addEventListener(LIVE ? "popstate" : "hashchange", () => { if (D) render(); });
const notFound = (what) => $("#main").replaceChildren(el("div", {class: "card"}, [el("p", {}, what + " is not in the data."), el("a", {class: "route", href: hrefFor("chats")}, "← All chats")]));
function resultsScreen() {
  const m = $("#main"); m.replaceChildren();
  resultsTop(m); compare(m);
  m.append(el("div", {class: "warn"}, "Single annotator, one model, hand-labelled claims. Every number here is pilot-sized and is not a general finding."));
  m.append(el("p", {}, el("a", {class: "btn primary route", href: hrefFor("chats")}, "Explore the chats →")));
}
function chatsScreen() { const m = $("#main"); m.replaceChildren(); chatsList(m); }
function experimentsScreen() {
  const m = $("#main"); m.replaceChildren();
  exposure(m);
  const box = el("div", {id: "attr"}, el("h2", {class: "sec"}, "Why answers changed"));
  m.append(box);
  if (window.renderAttribution) window.renderAttribution(box, ATTR, cw);
}
function render() {
  if (ag2timer) { clearInterval(ag2timer); ag2timer = null; }
  route = parseRoute();
  const nav = $("#nav"); nav.replaceChildren();
  TABS.forEach(([k, label, tip]) => nav.append(el("a", Object.assign({class: "route", href: hrefFor(...(k === "results" ? [] : [k])), title: tip}, k === route.tab ? {"aria-current": "page"} : {}), label)));
  const titles = {results: "Results", chats: "Chats", experiments: "Experiments"};
  document.title = titles[route.tab] + " · MIRADE Research";
  if (route.tab === "chats" && route.ag2) { ag2sid = route.ag2; if (!D.sessions.some(s => s.id === ag2sid && s.set === "ag2")) notFound("That AG2 chat"); else { ag2k = 0; ag2view(); } }
  else if (route.tab === "chats" && route.chat) { sid = route.chat; if (!D.sessions.some(s => s.id === sid && s.set !== "ag2")) notFound("That chat"); else session(); }
  else if (route.tab === "chats") chatsScreen();
  else if (route.tab === "experiments") experimentsScreen();
  else resultsScreen();
  window.scrollTo(0, 0);
}
let rt = null, lastW = 0;
addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => { const w = cw(); if (D && !route.ag2 && Math.abs(w - lastW) > 30) { lastW = w; const y = scrollY; render(); scrollTo(0, y); } }, 200); });
fetch(DATA).then(r => r.json()).then(d => { D = d; const nAg = D.sessions.filter(s => s.set === "ag2").length; $("#sub").textContent = `Replay of ${D.sessions.length} recorded chats${nAg ? ` (${D.sessions.length - nAg} scenario, ${nAg} real AG2)` : ""} · ${D.model} · no live model calls`; lastW = cw(); render(); })
  .catch(() => { $("#main").replaceChildren(el("p", {}, "Could not load data.json. Run scripts/build_dashboard_data.py first.")); });
