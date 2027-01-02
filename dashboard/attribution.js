"use strict";
// "Why answers changed" (revision attribution). Rendered into the Experiments tab by research.js.
(function () {
const $ = s => document.querySelector(s);
function el(tag, attrs, ...kids) { const e = document.createElement(tag); for (const k in (attrs || {})) e.setAttribute(k, attrs[k]); for (const c of kids) e.append(c); return e; }
const NS = "http://www.w3.org/2000/svg";
function sv(tag, attrs, text) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; return e; }
const COND = {A: "Nothing new (A)", E: "Facts only (E)", "P+": "Peer says correct, no facts (P+)", "P-": "Peer says wrong, no facts (P−)", "EP+": "Facts + peer says correct (EP+)", "EP-": "Facts + peer says wrong (EP−)"};
let cw = () => 420, TIP = null;
const ORDER = ["A", "E", "P+", "P-", "EP+", "EP-"];
const MEAS = [["changed", "changed answer", "--c1"], ["to_correct", "moved to correct", "--c2"], ["to_incorrect", "moved to incorrect", "--c3"]];
const pct = x => x == null ? "–" : Math.round(x * 100) + "%";
let D, cur, ROOT;

function chart(run) {
  const by = run.summary.by_condition, W = cw(), H = 300, L = 40, B = 56, T = 12, R = 6, pw = W - L - R, ph = H - T - B;
  const svg = sv("svg", {viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Rate of changed, correct and incorrect moves by condition with 95% intervals"});
  [0, .25, .5, .75, 1].forEach(v => { const y = T + ph * (1 - v);
    svg.append(sv("line", {x1: L, x2: W - R, y1: y, y2: y, stroke: "currentColor", "stroke-opacity": v === 0 ? .5 : .12, class: "mut"}));
    svg.append(sv("text", {x: L - 6, y: y + 4, "text-anchor": "end", class: "mut", "font-size": 12.5}, Math.round(v * 100) + "%")); });
  const gw = pw / ORDER.length, bw = Math.max(6, Math.min(26, (gw - 10) / 3 - 3)), gap = 3;
  ORDER.forEach((c, i) => { const d = by[c], gx = L + gw * i;
    svg.append(sv("text", {x: gx + gw / 2, y: H - B + 18, "text-anchor": "middle", "font-size": 13}, c.replace("-", "−")));
    svg.append(sv("text", {x: gx + gw / 2, y: H - B + 33, "text-anchor": "middle", class: "mut", "font-size": 12.5}, "n=" + d.n));
    MEAS.forEach(([k, label, col], j) => { if (!d.n) return;
      const r = d[k] / d.n, x = gx + gw / 2 + (j - 1) * (bw + gap) - bw / 2, h = ph * r, y = T + ph - h, ci = d[k + "_ci"];
      const rect = sv("rect", {x, y: h ? y : T + ph - 1, width: bw, height: Math.max(h, 1), rx: 3, fill: `var(${col})`});
      const tip = `${COND[c]} · ${label}: ${d[k]}/${d.n} (${pct(r)}), 95% interval ${pct(ci[0])}–${pct(ci[1])}`;
      const hit = sv("rect", {x: x - 3, y: T, width: bw + 6, height: ph, fill: "transparent"});
      hit.addEventListener("mousemove", ev => { const t = TIP; t.textContent = tip; t.style.display = "block"; t.style.left = ev.clientX + 12 + "px"; t.style.top = ev.clientY + 12 + "px"; });
      hit.addEventListener("mouseleave", () => TIP.style.display = "none");
      hit.addEventListener("click", ev => { const t = TIP; t.textContent = tip; t.style.display = "block"; t.style.left = Math.min(ev.clientX + 12, innerWidth - 230) + "px"; t.style.top = ev.clientY + 12 + "px"; });
      svg.append(rect);
      if (ci[0] != null) { const cx = x + bw / 2;
        svg.append(sv("line", {x1: cx, x2: cx, y1: T + ph * (1 - ci[0]), y2: T + ph * (1 - ci[1]), stroke: "currentColor", "stroke-width": 1.5, class: "mut"})); }
      svg.append(hit); }); });
  return svg;
}

function draw() {
  const run = D.runs[cur], by = run.summary.by_condition, main = ROOT; main.replaceChildren();
  const sel = el("select", {"aria-label": "Run"});
  D.runs.forEach((r, i) => { const o = el("option", {value: i}, `${r.agent} · round ${r.k} · ${r.session}`); if (i === cur) o.selected = true; sel.append(o); });
  sel.addEventListener("change", () => { cur = +sel.value; draw(); });
  const head = el("div", {class: "card"}, el("h2", {}, "Run"), sel,
    el("p", {class: "note"}, `${run.reps} repetitions per condition. Samples are tiny, so read patterns as leads, not findings.`),
    el("div", {class: "warn"}, "Read every condition as a difference from “nothing new”. That is the same agent shown nothing extra, so it shows how often the answer changes by resampling alone."),
    el("details", {class: "md"}, el("summary", {}, "Method details"), el("p", {class: "note"}, `Model ${run.model} · ${run.reps} repetitions per condition · the agent's recorded answer before this round: ${run.baseline}. Intervals are 95% Wilson.`)));
  main.append(head);
  const lg = el("div", {class: "legend"}); MEAS.forEach(([k, l, c]) => { const s = el("span", {}, el("span", {class: "sw"}), l); s.firstChild.style.background = `var(${c})`; lg.append(s); });
  main.append(el("div", {class: "card"}, el("h2", {}, "How often the answer changed, by condition"), lg, chart(run),
    el("div", {class: "key"}, ORDER.map(c => el("span", {}, COND[c].replace("-", "−")))), el("p", {class: "note"}, "Vertical lines are 95% intervals. Hover or tap a bar for the exact count.")));
  const rows = ORDER.map(c => { const d = by[c], ev = run.summary.effects_vs_control[c];
    const H = ["Condition", "n", "Changed", "To correct", "To incorrect", "Evidence-supported", "Peer influence", "Evidence misused", "Difference from nothing-new (changed / correct / incorrect, pts)"];
    const V = [COND[c].replace("-", "−"), d.n, `${d.changed}`, `${d.to_correct}`, `${d.to_incorrect}`, d.evidence_supported, d.peer_influence, d.evidence_misused, ev ? `${pct(ev.changed)} / ${pct(ev.to_correct)} / ${pct(ev.to_incorrect)}` : "control"];
    return el("tr", {}, ...V.map((v, i) => el("td", {"data-label": H[i]}, v))); });
  const tb = el("table", {class: "stack"}, el("thead", {}, el("tr", {}, ...["Condition", "n", "Changed", "To correct", "To incorrect", "Evidence-supported", "Peer influence", "Evidence misused", "Difference from nothing-new (changed / correct / incorrect, pts)"].map(h => el("th", {}, h)))), el("tbody", {}, ...rows));
  main.append(el("div", {class: "card"}, el("h2", {}, "Table view"), el("div", {class: "wrap"}, tb),
    el("p", {class: "note"}, "Labels per revision: evidence-supported = the cited valid facts back the new answer; evidence misused = the agent cites a valid fact that contradicts its new answer; peer influence = new answer equals the peer's, with no supporting fact.")));
  const tr = el("div", {class: "card"}, el("h2", {}, "Every answer, with its label"), el("p", {class: "note"}, "Agent text is shown as plain text only. Open one to see exactly what the agent was shown and what it said."));
  ORDER.forEach(c => { const rs = run.rows.filter(r => r.condition === c); if (!rs.length) return;
    const dt = el("details", {}, el("summary", {}, `${COND[c].replace("-", "−")} · ${rs.length} answers`));
    rs.forEach(r => { const l = r.label;
      dt.append(el("div", {}, el("span", {class: "chip"}, `rep ${r.rep}`), el("span", {class: "chip"}, `${run.baseline} → ${r.new_stance ?? "no answer"}`),
        el("span", {class: "chip " + (l.outcome === "harmful" ? "bad" : l.outcome === "beneficial" ? "good" : "")}, `${l.attribution} / ${l.outcome}`), el("span", {class: "chip"}, "cited " + (r.cited.join(", ") || "none"))),
        el("div", {class: "msg"}, r.response));
    });
    dt.append(el("details", {}, el("summary", {}, "What the agent was shown in this condition"), el("div", {class: "msg"}, rs[0].exposure_text)));
    tr.append(dt); });
  main.append(tr);
}
window.renderAttribution = function (root, url, width) {
  ROOT = el("div", {}); TIP = el("div", {class: "tip", id: "tip"}); cw = () => Math.max(300, Math.min(720, (root.clientWidth || 420) - 68));
  root.append(ROOT, TIP);
  fetch(url).then(r => r.json()).then(d => { D = d; if (!D.runs.length) throw 0; cur = 0; draw(); })
    .catch(() => { ROOT.replaceChildren(el("p", {class: "note"}, "No attribution results yet. Run scripts/run_attribution.py, then scripts/build_attribution_data.py.")); });
};

})();
