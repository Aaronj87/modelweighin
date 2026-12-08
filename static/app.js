"use strict";
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const PALETTE = ["#e8442e","#1d9e62","#2563eb","#ffb400","#8b5cf6","#ec4899","#0ea5a4","#f97316","#64748b","#84cc16"];
let BOOT = null;
const colorOf = (name) => {
  if (!BOOT) return PALETTE[0];
  const idx = BOOT.providers.findIndex((p) => p.name === name);
  return PALETTE[(idx >= 0 ? idx : 0) % PALETTE.length];
};
const scopeQ = () => {
  const v = $("#scopeSel").value;
  return v === "" ? "" : `simulated=${v}`;
};
const withScope = (url) => {
  const q = scopeQ();
  return q ? url + (url.includes("?") ? "&" : "?") + q : url;
};
async function api(url, opts) {
  const res = await fetch(url, opts);
  if (!res.ok) throw new Error((await res.text()).slice(0, 300));
  return res.json();
}
const money = (v) => "$" + Number(v || 0).toFixed(4);
const pct = (v) => (v === null || v === undefined) ? "n/a" : (v * 100).toFixed(0) + "%";

/* ---------- theme ---------- */
$("#themeBtn").addEventListener("click", () => {
  const html = document.documentElement;
  const dark = html.getAttribute("data-theme") !== "dark";
  html.setAttribute("data-theme", dark ? "dark" : "light");
  $("#themeBtn").textContent = dark ? "Light mode" : "Dark mode";
});

/* ---------- tabs ---------- */
document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b === btn));
    document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("active", p.id === "tab-" + btn.dataset.tab));
    if (btn.dataset.tab === "history") loadHistory();
    if (btn.dataset.tab === "dashboard") loadDashboard();
  });
});

/* ---------- hardware ---------- */
function renderHw(hw) {
  const ram = hw.ram ? `${hw.ram.used_mb}/${hw.ram.total_mb} MB (${hw.ram.percent}%)` : "n/a";
  const gpu = hw.gpu ? `${esc(hw.gpu.name)} at ${hw.gpu.util_percent}% , ${hw.gpu.mem_used_mb}/${hw.gpu.mem_total_mb} MB` : "not available";
  $("#hwStrip").innerHTML =
    `<span>Local machine CPU: <b>${hw.cpu_percent ?? "n/a"}%</b> (${hw.cpu_count} cores)</span>` +
    `<span>RAM: <b>${ram}</b></span><span>GPU: <b>${gpu}</b></span>` +
    `<span class="status">Sampled live; GPU only when nvidia-smi answers.</span>`;
}

/* ---------- dashboard ---------- */
async function loadDashboard() {
  const data = await api(withScope("/api/leaderboard"));
  const board = data.leaderboard;
  const el = $("#leaderboard");
  if (!board.length) {
    el.innerHTML = "<p class='hint'>No results yet. Load the demo data or run a benchmark.</p>";
    $("#modelCards").innerHTML = ""; $("#scatter").innerHTML = ""; $("#radar").innerHTML = "";
    $("#localCloud").innerHTML = ""; return;
  }
  el.innerHTML = `<table><thead><tr><th>Model</th><th>Where</th><th>Avg score</th><th>Pass rate</th>
    <th>Reliability</th><th>Avg latency</th><th>Avg cost/req</th><th>Attempts</th><th>Errors</th></tr></thead>
    <tbody>${board.map((b) => `<tr>
      <td><span class="dot" style="background:${colorOf(b.provider_name)}"></span><b>${esc(b.provider_name)}</b><br><span class="status">${esc(b.model)}</span></td>
      <td>${esc(b.location)}</td>
      <td class="score">${b.avg_score ?? "n/a"}</td>
      <td>${pct(b.pass_rate)}</td>
      <td class="score">${b.reliability && b.reliability.score !== null ? b.reliability.score : "n/a"}</td>
      <td>${Math.round(b.avg_latency_ms)} ms</td><td>${money(b.avg_cost)}</td>
      <td>${b.attempts}</td><td>${b.errors + b.timeouts}</td></tr>`).join("")}</tbody></table>`;
  $("#modelCards").innerHTML = board.map((b) => {
    const rel = b.reliability || {components: {}};
    const comps = Object.entries(rel.components || {}).map(([k, v]) => `${esc(k)}: ${(v * 100).toFixed(0)}%`).join(" · ");
    return `<div class="card" style="--team:${colorOf(b.provider_name)}">
      <div class="loc">${esc(b.location)} ${BOOT.demo_run_id && b.provider_name.startsWith("Demo") ? '<span class="sim-tag">SIMULATED</span>' : ""}</div>
      <h4>${esc(b.provider_name)}</h4><div class="status">${esc(b.model)}</div>
      <div class="big">${b.reliability && b.reliability.score !== null ? b.reliability.score : "n/a"}</div>
      <div class="status">Reliability Score (see Methodology)</div>
      <p class="status">${esc(comps)}</p>
      <p>Avg score <b>${b.avg_score ?? "n/a"}</b> · Pass <b>${pct(b.pass_rate)}</b><br>
      Latency <b>${Math.round(b.avg_latency_ms)} ms</b> · Cost/req <b>${money(b.avg_cost)}</b></p></div>`;
  }).join("");
  renderScatter(board);
  renderLocalCloud(board);
  const cs = await api(withScope("/api/category-scores"));
  renderRadar(cs);
}

function renderScatter(board) {
  const pts = board.filter((b) => b.avg_score !== null && b.avg_score !== undefined);
  if (!pts.length) { $("#scatter").innerHTML = "<p class='hint'>No scored data.</p>"; return; }
  const W = 520, H = 300, P = 46;
  const maxCost = Math.max(...pts.map((p) => p.avg_cost), 0.0001);
  const x = (s) => P + s * (W - 2 * P);
  const y = (c) => H - P - (c / maxCost) * (H - 2 * P);
  const circles = pts.map((p) => `<circle cx="${x(p.avg_score)}" cy="${y(p.avg_cost)}" r="8" fill="${colorOf(p.provider_name)}" opacity="0.85"><title>${esc(p.provider_name)}: score ${p.avg_score}, cost ${money(p.avg_cost)}</title></circle>
    <text x="${x(p.avg_score) + 11}" y="${y(p.avg_cost) + 4}">${esc(p.provider_name)}</text>`).join("");
  $("#scatter").innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%">
    <line x1="${P}" y1="${H - P}" x2="${W - P}" y2="${H - P}" stroke="currentColor" opacity=".3"/>
    <line x1="${P}" y1="${P}" x2="${P}" y2="${H - P}" stroke="currentColor" opacity=".3"/>
    <text x="${W / 2}" y="${H - 8}" text-anchor="middle">average score</text>
    <text x="14" y="${H / 2}" transform="rotate(-90 14 ${H / 2})" text-anchor="middle">avg cost per request</text>
    ${circles}</svg>`;
}

function renderRadar(cs) {
  const cats = cs.categories;
  const names = Object.keys(cs.scores).slice(0, 4);
  if (!cats.length || !names.length) { $("#radar").innerHTML = "<p class='hint'>No category data.</p>"; return; }
  const W = 460, H = 340, cx = W / 2, cy = H / 2, R = 120;
  const pt = (i, v) => {
    const a = (Math.PI * 2 * i) / cats.length - Math.PI / 2;
    return [cx + Math.cos(a) * R * v, cy + Math.sin(a) * R * v];
  };
  let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%">`;
  for (const ring of [0.25, 0.5, 0.75, 1]) {
    svg += `<polygon points="${cats.map((_, i) => pt(i, ring).join(",")).join(" ")}" fill="none" stroke="currentColor" opacity=".18"/>`;
  }
  cats.forEach((c, i) => {
    const [lx, ly] = pt(i, 1.18);
    svg += `<text x="${lx}" y="${ly}" text-anchor="middle">${esc(c.split(" ")[0])}</text>`;
  });
  for (const name of names) {
    const vals = cats.map((c) => (cs.scores[name] && cs.scores[name][c]) || 0);
    svg += `<polygon points="${vals.map((v, i) => pt(i, v).join(",")).join(" ")}" fill="${colorOf(name)}" fill-opacity=".18" stroke="${colorOf(name)}" stroke-width="2"/>`;
  }
  svg += "</svg>";
  svg += `<div class="legend">${names.map((n) => `<span><span class="dot" style="background:${colorOf(n)}"></span>${esc(n)}</span>`).join("")}</div>`;
  $("#radar").innerHTML = svg;
}

function renderLocalCloud(board) {
  const group = (loc) => board.filter((b) => b.location === loc);
  const cell = (title, rows) => `<div><h3>${title}</h3>${rows.length ? rows.map((b) =>
    `<p><span class="dot" style="background:${colorOf(b.provider_name)}"></span><b>${esc(b.provider_name)}</b> - score ${b.avg_score ?? "n/a"}, reliability ${b.reliability ? b.reliability.score : "n/a"}, ${money(b.avg_cost)}/req, ${Math.round(b.avg_latency_ms)} ms</p>`).join("") : "<p class='hint'>No data.</p>"}</div>`;
  $("#localCloud").innerHTML = cell("Local models", group("local")) + cell("Cloud models", group("cloud"));
}

/* ---------- run tab ---------- */
function renderRunPickers() {
  $("#runTasks").innerHTML = BOOT.tasks.map((t) =>
    `<label class="checkline"><input type="checkbox" class="run-task" value="${t.id}" checked> ${esc(t.name)} <span class="status">(${esc(t.category)}, x${t.repeats})</span></label>`).join("");
  $("#runProviders").innerHTML = BOOT.providers.map((p) =>
    `<label class="checkline"><input type="checkbox" class="run-prov" value="${p.id}" ${p.kind === "demo" ? "" : "checked"}> ${esc(p.name)} <span class="status">(${esc(p.model)}, ${esc(p.location)})</span></label>`).join("");
}
let pollTimer = null;
async function pollRun(runId) {
  const data = await api("/api/runs/" + runId);
  const r = data.run;
  $("#runStatus").textContent = `Run #${r.id}: ${r.status} - ${data.results.length} results so far, estimated cost ${money(r.total_cost)}${r.notes ? " - " + r.notes : ""}`;
  if (["running"].includes(r.status)) {
    pollTimer = setTimeout(() => pollRun(runId), 1500);
  } else {
    $("#startRunBtn").disabled = false; $("#cancelRunBtn").disabled = true;
    loadDashboard(); loadHistory(); fillCompareRuns();
  }
}
$("#startRunBtn").addEventListener("click", async () => {
  const taskIds = [...document.querySelectorAll(".run-task:checked")].map((c) => Number(c.value));
  const provIds = [...document.querySelectorAll(".run-prov:checked")].map((c) => Number(c.value));
  try {
    const out = await api("/api/runs", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({task_ids: taskIds, provider_ids: provIds,
        spending_cap: parseFloat($("#capInput").value), temperature: parseFloat($("#tempInput").value),
        max_tokens: parseInt($("#maxTokInput").value, 10)})});
    $("#runStatus").textContent = `Run #${out.run_id} started.`;
    $("#startRunBtn").disabled = true; $("#cancelRunBtn").disabled = false;
    pollRun(out.run_id);
  } catch (e) { $("#runStatus").textContent = "Could not start: " + e.message; }
});
$("#cancelRunBtn").addEventListener("click", async () => {
  await api("/api/runs/cancel", {method: "POST"});
  $("#runStatus").textContent = "Cancellation requested...";
});

/* ---------- compare ---------- */
async function fillCompareRuns() {
  const data = await api("/api/runs");
  $("#compareRunSel").innerHTML = data.runs.map((r) =>
    `<option value="${r.id}">#${r.id} ${esc(r.suite_name)} - ${esc(r.status)}${r.simulated ? " (SIMULATED)" : ""}</option>`).join("");
}
$("#loadCompareBtn").addEventListener("click", loadCompare);
$("#blindToggle").addEventListener("change", loadCompare);
async function loadCompare() {
  const runId = $("#compareRunSel").value;
  if (!runId) return;
  const data = await api("/api/runs/" + runId);
  const blind = $("#blindToggle").checked;
  const byTask = {};
  const alias = {};
  let n = 0;
  for (const r of data.results) {
    if (!(r.provider_name in alias)) alias[r.provider_name] = "Model " + String.fromCharCode(65 + n++);
    (byTask[r.task_name] = byTask[r.task_name] || []).push(r);
  }
  const label = (name) => blind ? alias[name] : name;
  $("#compareOut").innerHTML = (data.run.simulated ? '<p><span class="sim-tag">SIMULATED</span></p>' : "") +
    Object.entries(byTask).map(([task, rows]) => {
      const best = Math.max(...rows.filter((r) => r.score !== null).map((r) => r.score), -1);
      return `<h3>${esc(task)} <span class="status">(${esc(rows[0].category)})</span></h3><div class="cmp-grid">` +
        rows.map((r) => `<div class="cmp-card" style="--team:${colorOf(r.provider_name)}">
          <b>${esc(label(r.provider_name))}</b> ${r.score === best && r.score !== null ? " - best" : ""}<br>
          <span class="status">status ${esc(r.status)} · score ${r.score ?? "n/a"} · ${r.passed ? '<span class="pass">PASS</span>' : (r.passed === 0 ? '<span class="fail">FAIL</span>' : "")} · ${Math.round(r.latency_ms)} ms · ${money(r.cost)}${r.tokens_estimated ? " · tokens est." : ""}</span>
          <pre>${esc(r.response_text || r.error || "")}</pre>
          <span class="status">${esc((r.eval_detail && r.eval_detail.detail) || "")}</span></div>`).join("") + "</div>";
    }).join("");
}

/* ---------- recommend ---------- */
function fillRecommend() {
  $("#selCategory").innerHTML = BOOT.categories.map((c) => `<option>${esc(c)}</option>`).join("");
  $("#simProvider").innerHTML = BOOT.providers.map((p) => `<option value="${p.id}">${esc(p.name)} (${esc(p.model)})</option>`).join("");
}
$("#selBtn").addEventListener("click", async () => {
  const q = new URLSearchParams({category: $("#selCategory").value, quality: $("#wQuality").value,
    cost: $("#wCost").value, speed: $("#wSpeed").value});
  const scope = scopeQ(); if (scope) q.set("simulated", scope.split("=")[1]);
  const out = await api("/api/selector?" + q.toString());
  if (!out.recommendation) {
    $("#selectorOut").innerHTML = `<p class="fail">${esc(out.reason)}</p>`; return;
  }
  const rec = out.recommendation;
  $("#selectorOut").innerHTML = `<div class="card" style="--team:${colorOf(rec.provider_name)}">
    <h4>Recommended: ${esc(rec.provider_name)} (${esc(rec.model)}, ${esc(rec.location)})</h4>
    <p>${esc(rec.why)}</p></div>
    <table><thead><tr><th>Model</th><th>Avg score</th><th>Pass rate</th><th>Avg cost</th><th>Avg latency</th><th>Samples</th><th>Combined</th></tr></thead>
    <tbody>${out.evidence.map((e) => `<tr><td>${esc(e.provider_name)}</td><td>${e.avg_score}</td><td>${pct(e.pass_rate)}</td><td>${money(e.avg_cost)}</td><td>${Math.round(e.avg_latency_ms)} ms</td><td>${e.samples}</td><td class="score">${e.combined}</td></tr>`).join("")}</tbody></table>`;
});
$("#routerBtn").addEventListener("click", async () => {
  const out = await api(withScope("/api/router"));
  const rows = Object.entries(out.routes);
  $("#routerOut").innerHTML = (out.simulated ? '<p><span class="sim-tag">SIMULATED</span></p>' : "") +
    (rows.length ? `<table><thead><tr><th>Category</th><th>Route to</th><th>Model</th><th>Evidence</th></tr></thead><tbody>` +
      rows.map(([cat, r]) => `<tr><td>${esc(cat)}</td><td><b>${esc(r.provider)}</b> (${esc(r.location)})</td><td>${esc(r.model)}</td>
        <td class="status">score ${r.evidence.avg_score}, pass ${pct(r.evidence.pass_rate)}, ${money(r.evidence.avg_cost_per_request)}/req, ${r.evidence.samples} samples</td></tr>`).join("") +
      "</tbody></table>" : "<p class='hint'>No measured data yet, so no routing table can be built.</p>");
  const scope = scopeQ();
  $("#routerJsonLink").href = "/api/router" + (scope ? "?" + scope : "");
  $("#routerYamlLink").href = "/api/router.yaml" + (scope ? "?" + scope : "");
});
$("#simBtn").addEventListener("click", async () => {
  const body = {provider_id: Number($("#simProvider").value), requests_per_day: Number($("#simReq").value),
    avg_prompt_tokens: Number($("#simPt").value), avg_completion_tokens: Number($("#simCt").value),
    hardware_cost_per_hour: $("#simHw").value ? Number($("#simHw").value) : null};
  const out = await api("/api/simulator", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  $("#simOut").innerHTML = `<div class="card"><h4>${esc(out.label)}</h4>
    <p><b>${esc(out.provider)}</b> (${esc(out.model)}, ${esc(out.location)})<br>
    Per request (API): ${money(out.cost_per_request_api_usd)} · Daily: <b>$${out.daily_total_usd}</b> (API $${out.daily_api_usd} + hardware $${out.daily_hardware_usd})<br>
    Monthly: <b>$${out.monthly_total_usd}</b> · Annual: <b>$${out.annual_total_usd}</b></p>
    <p class="status">${esc(out.note)}</p></div>`;
});

/* ---------- tasks & providers ---------- */
function renderTasks() {
  $("#taskList").innerHTML = `<table><thead><tr><th>Task</th><th>Category</th><th>Evaluator</th><th>Repeats</th><th>Suite</th></tr></thead>
    <tbody>${BOOT.tasks.map((t) => `<tr><td><b>${esc(t.name)}</b></td><td>${esc(t.category)}</td><td>${esc(t.eval_type)}</td><td>${t.repeats}</td><td>${esc(t.suite)}${t.builtin ? "" : " (custom)"}</td></tr>`).join("")}</tbody></table>`;
}
$("#taskForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  let cfg = {};
  try { cfg = JSON.parse(fd.get("eval_config") || "{}"); } catch { $("#taskFormMsg").textContent = "Evaluator config is not valid JSON."; return; }
  const body = {name: fd.get("name"), category: fd.get("category"), prompt: fd.get("prompt"),
    eval_type: fd.get("eval_type"), eval_config: cfg, repeats: Number(fd.get("repeats")), suite: "Custom"};
  await api("/api/tasks", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  $("#taskFormMsg").textContent = "Saved.";
  await boot();
});
function renderProviders() {
  $("#providerList").innerHTML = `<table><thead><tr><th>Provider</th><th>Kind</th><th>Model</th><th>Where</th><th>Base URL</th><th>Prices in/out ($/1M)</th><th>Key env var</th></tr></thead>
    <tbody>${BOOT.providers.map((p) => `<tr><td><span class="dot" style="background:${colorOf(p.name)}"></span><b>${esc(p.name)}</b></td><td>${esc(p.kind)}</td><td>${esc(p.model)}</td><td>${esc(p.location)}</td><td class="status">${esc(p.base_url)}</td><td>${p.price_in} / ${p.price_out}</td><td>${esc(p.api_key_env || "-")}</td></tr>`).join("")}</tbody></table>`;
}
$("#providerForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const body = {name: fd.get("name"), kind: fd.get("kind"), base_url: fd.get("base_url"), model: fd.get("model"),
    location: fd.get("location"), timeout_s: Number(fd.get("timeout_s")), price_in: Number(fd.get("price_in")),
    price_out: Number(fd.get("price_out")), api_key_env: fd.get("api_key_env"), api_key: fd.get("api_key") || undefined};
  const out = await api("/api/providers", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  $("#providerFormMsg").textContent = "Saved. " + (out.api_key_stored ? "Key stored in the local gitignored secrets file only." : "");
  e.target.querySelector('[name="api_key"]').value = "";
  await boot();
});

/* ---------- history ---------- */
async function loadHistory() {
  const data = await api("/api/runs");
  $("#runHistory").innerHTML = data.runs.length ? `<table><thead><tr><th>Run</th><th>Suite</th><th>Status</th><th>Data</th><th>Est. cost</th><th>When</th><th>Exports</th></tr></thead>
    <tbody>${data.runs.map((r) => `<tr><td>#${r.id}</td><td>${esc(r.suite_name)}</td><td>${esc(r.status)}</td>
      <td>${r.simulated ? '<span class="sim-tag">SIMULATED</span>' : "real"}</td><td>${money(r.total_cost)}</td><td class="status">${esc(r.created_at)}</td>
      <td><a href="/api/export/run/${r.id}.json">JSON</a> · <a href="/api/export/run/${r.id}.csv">CSV</a> · <a href="/api/export/report/${r.id}.md">Report MD</a> · <a href="/report/run/${r.id}">Report HTML</a></td></tr>`).join("")}</tbody></table>`
    : "<p class='hint'>No runs yet.</p>";
  renderTrend(data.runs);
}
async function renderTrend(runs) {
  const done = runs.filter((r) => r.status === "completed").slice(0, 12).reverse();
  if (!done.length) { $("#trend").innerHTML = "<p class='hint'>No completed runs.</p>"; return; }
  const perProvider = {};
  for (const run of done) {
    const detail = await api("/api/runs/" + run.id);
    const acc = {};
    for (const r of detail.results) {
      if (r.score === null || r.status !== "ok") continue;
      (acc[r.provider_name] = acc[r.provider_name] || []).push(r.score);
    }
    for (const [name, vals] of Object.entries(acc)) {
      (perProvider[name] = perProvider[name] || []).push({run: run.id, avg: vals.reduce((a, b) => a + b, 0) / vals.length});
    }
  }
  const names = Object.keys(perProvider);
  if (!names.length) { $("#trend").innerHTML = "<p class='hint'>No scored runs.</p>"; return; }
  const W = 560, H = 240, P = 36;
  const maxRun = Math.max(...done.map((r) => r.id));
  const minRun = Math.min(...done.map((r) => r.id));
  const X = (id) => P + ((id - minRun) / Math.max(1, maxRun - minRun)) * (W - 2 * P);
  const Y = (v) => H - P - v * (H - 2 * P);
  let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%">`;
  for (const name of names) {
    const pts = perProvider[name].map((d) => `${X(d.run)},${Y(d.avg)}`).join(" ");
    svg += `<polyline points="${pts}" fill="none" stroke="${colorOf(name)}" stroke-width="2"/>`;
    svg += perProvider[name].map((d) => `<circle cx="${X(d.run)}" cy="${Y(d.avg)}" r="3.5" fill="${colorOf(name)}"><title>${esc(name)} run #${d.run}: ${d.avg.toFixed(3)}</title></circle>`).join("");
  }
  svg += "</svg>";
  svg += `<div class="legend">${names.map((n) => `<span><span class="dot" style="background:${colorOf(n)}"></span>${esc(n)}</span>`).join("")}</div>`;
  $("#trend").innerHTML = svg;
}

/* ---------- demo & boot ---------- */
$("#demoBtn").addEventListener("click", async () => {
  const out = await api("/api/demo/load", {method: "POST"});
  $("#demoBtn").textContent = "Demo data loaded (run #" + out.demo_run_id + ")";
  await boot();
});
$("#scopeSel").addEventListener("change", () => { loadDashboard(); });
async function boot() {
  BOOT = await api("/api/bootstrap");
  renderHw(BOOT.hardware);
  $("#demoBanner").classList.toggle("hidden", !BOOT.demo_run_id);
  if (BOOT.demo_run_id) $("#demoBtn").textContent = "Demo data loaded (run #" + BOOT.demo_run_id + ")";
  renderRunPickers(); renderTasks(); renderProviders(); fillRecommend();
  await loadDashboard(); await fillCompareRuns(); await loadHistory();
}
boot().catch((e) => { document.body.insertAdjacentHTML("afterbegin", "<p class='fail'>Failed to load: " + esc(e.message) + "</p>"); });
