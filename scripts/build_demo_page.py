"""Build demo/index.html: a static replay of recorded live answers (demo/replay.json).

    uv run python scripts/build_demo_page.py

One self-contained file (no external scripts or fonts), safe to host anywhere.
All recorded text is inserted with textContent, never as HTML.
"""

from __future__ import annotations

import json

from dhs_agent.config import PROJECT_ROOT

REPO = "https://github.com/gondamol/dhs-data-agent"
CASE = "https://gondamol.github.io/projects/ai-applications/dhs-data-agent/"

PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>DHS data agent: recorded demo</title>
<style>
:root{--ink:#1d2433;--muted:#5b6475;--line:#e3e6ec;--soft:#f5f7fa;--accent:#1f5f8b;--ok:#2e7d4f;--warn:#9a5b00}
*{box-sizing:border-box} body{margin:0;font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:var(--ink);background:#fff}
main{max-width:56rem;margin:0 auto;padding:2rem 1.25rem 4rem}
h1{font-size:1.7rem;margin:.2rem 0 .3rem} .sub{color:var(--muted);margin:0 0 1.2rem}
.banner{background:var(--soft);border:1px solid var(--line);border-radius:8px;padding:.7rem 1rem;font-size:.92rem;color:var(--muted);margin-bottom:1.4rem}
.banner a,.back{color:var(--accent)}
.qs{display:grid;gap:.5rem;margin-bottom:1.6rem}
.qs button{text-align:left;font:inherit;padding:.65rem .9rem;border:1px solid var(--line);border-radius:8px;background:#fff;cursor:pointer;color:var(--ink)}
.qs button:hover{border-color:var(--accent)} .qs button.on{border-color:var(--accent);background:#eef5fa}
.panel{border-top:2px solid var(--line);padding-top:1.2rem;display:none} .panel.show{display:block}
.label{font-size:.78rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:1.2rem 0 .4rem}
.step{border:1px solid var(--line);border-radius:6px;margin:.35rem 0;background:#fff;opacity:0;transform:translateY(4px);transition:all .25s}
.step.in{opacity:1;transform:none} .step summary{cursor:pointer;padding:.45rem .7rem;font-size:.92rem}
.step code{background:var(--soft);padding:.05rem .3rem;border-radius:4px;font-size:.85rem}
.step pre{margin:0;padding:.6rem .8rem;background:var(--soft);font-size:.78rem;white-space:pre-wrap;word-break:break-word;max-height:16rem;overflow:auto}
.tool{font-weight:600;color:var(--accent)} .err{color:#b3261e}
.thinking{color:var(--muted);font-style:italic;font-size:.92rem;min-height:1.4rem}
.facts{list-style:none;padding:0;margin:0}
.facts li{padding:.6rem .8rem;border-left:3px solid var(--ok);background:#f6faf7;margin:.4rem 0;border-radius:0 6px 6px 0}
.cite{display:inline-block;font-size:.75rem;color:var(--muted);background:#fff;border:1px solid var(--line);border-radius:4px;padding:0 .35rem;margin:.25rem .3rem 0 0}
.na{padding:.7rem .9rem;border-left:3px solid var(--warn);background:#fdf8ef;border-radius:0 6px 6px 0}
.notes p{margin:.3rem 0;color:var(--muted);font-size:.92rem}
table{border-collapse:collapse;width:100%;font-size:.88rem} th,td{border-bottom:1px solid var(--line);padding:.35rem .5rem;text-align:left} th{color:var(--muted);font-weight:600}
.meta{font-size:.85rem;color:var(--muted);margin-top:1rem}
footer{margin-top:2.5rem;font-size:.82rem;color:var(--muted)}
</style></head><body><main>
<p class="sub" style="margin:0"><a class="back" href="__CASE__">&larr; Case study</a></p>
<h1>DHS data agent</h1>
<p class="sub">Questions about Demographic and Health Survey statistics, answered through the public DHS API. Every number is checked against the data row it cites.</p>
<div class="banner"><b>Recorded demo.</b> These are real answers from a live run on __DATE__ with <code>__MODEL__</code>, replayed here so the page costs nothing to visit. The steps are the tool calls the agent actually made. To ask your own questions, run it from the <a href="__REPO__">repository</a>.</div>
<div class="qs" id="qs"></div>
<div class="panel" id="panel">
  <div class="label">Question</div><div id="q" style="font-weight:600"></div>
  <div class="label">What the agent did</div><div id="steps"></div><div id="thinking" class="thinking"></div>
  <div id="result"></div>
</div>
<footer>Data: The DHS Program API (ICF), api.dhsprogram.com. Portfolio project; not affiliated with The DHS Program.</footer>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
const D = JSON.parse(document.getElementById("data").textContent);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
const qs = document.getElementById("qs"); let timers = [];
D.answers.forEach((a, i) => { const b = el("button", "", a.question); b.onclick = () => show(i, b); qs.appendChild(b); });
function show(i, btn) {
  timers.forEach(clearTimeout); timers = [];
  document.querySelectorAll(".qs button").forEach(b => b.classList.remove("on")); btn.classList.add("on");
  const a = D.answers[i], steps = document.getElementById("steps"), result = document.getElementById("result"), thinking = document.getElementById("thinking");
  document.getElementById("panel").classList.add("show");
  document.getElementById("q").textContent = a.question; steps.replaceChildren(); result.replaceChildren();
  thinking.textContent = "Choosing a tool...";
  a.steps.forEach((s, k) => timers.push(setTimeout(() => {
    const d = el("details", "step"), sum = el("summary");
    sum.append(el("span", "tool" + (s.error ? " err" : ""), s.tool), " ");
    sum.append(el("code", "", JSON.stringify(s.input)));
    d.append(sum, el("pre", "", s.output + (s.truncated ? "\n[... shortened for display]" : "")));
    steps.appendChild(d); requestAnimationFrame(() => d.classList.add("in"));
    thinking.textContent = k < a.steps.length - 1 ? "Working..." : "Checking every number against the data...";
  }, 700 * (k + 1))));
  timers.push(setTimeout(() => { thinking.textContent = ""; renderResult(a, result); }, 700 * (a.steps.length + 1) + 700));
}
function renderResult(a, root) {
  root.append(el("div", "label", "Answer"));
  if (a.status === "not_available") {
    const box = el("div", "na"); box.append(el("b", "", "Not available in DHS data. "), a.explanation); root.append(box);
  } else {
    const ul = el("ul", "facts");
    a.facts.forEach(f => { const li = el("li", "", f.statement); const c = el("div");
      f.citations.filter(x => !x.startsWith("calculated")).forEach(x => c.append(el("span", "cite", x))); li.append(c); ul.append(li); });
    root.append(ul);
  }
  if (a.dropped.length) { const p = el("p", "", a.dropped.length + " statement(s) removed because their numbers did not match the data."); p.style.color = "#9a5b00"; root.append(p); }
  if (a.caveats.length) { root.append(el("div", "label", "Notes")); const n = el("div", "notes"); a.caveats.forEach(c => n.append(el("p", "", c))); root.append(n); }
  if (a.data.length) {
    root.append(el("div", "label", "Data behind the answer"));
    const t = el("table"), h = el("tr"); ["ref", "survey", "indicator", "row", "value"].forEach(x => h.append(el("th", "", x))); t.append(h);
    a.data.forEach(r => { const tr = el("tr");
      const cells = r.expression ? [r.ref, "calculated", "", r.expression, Math.round(r.value * 100) / 100] : [r.ref, r.survey_id, r.indicator_id, r.label, r.value];
      cells.forEach(x => tr.append(el("td", "", String(x)))); t.append(tr); });
    root.append(t);
  }
  root.append(el("div", "meta", a.steps.length + " tool calls · " + a.model_calls + " model calls · " + a.latency_s + " s · $" + a.cost_usd.toFixed(3) + " when recorded"));
}
</script></body></html>
"""


def main() -> int:
    replay = json.loads((PROJECT_ROOT / "demo" / "replay.json").read_text())
    data = json.dumps(replay, ensure_ascii=False).replace("</", "<\\/")
    html = (
        PAGE.replace("__DATA__", data)
        .replace("__DATE__", replay["recorded_at"])
        .replace("__MODEL__", replay["model"])
        .replace("__REPO__", REPO)
        .replace("__CASE__", CASE)
    )
    out = PROJECT_ROOT / "demo" / "index.html"
    out.write_text(html)
    print(f"wrote {out} ({len(html) // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
