"use strict";
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const fmt = (n, digits = 0) =>
  n == null
    ? "—"
    : n.toLocaleString("en-US", {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
      });
const usd = (n) =>
  n == null
    ? "—"
    : n.toLocaleString("en-US", {
        style: "currency",
        currency: "USD",
        maximumFractionDigits: Math.abs(n) < 0.01 ? 5 : 2,
      });
const pct = (n) => (n == null ? "—" : fmt(100 * n, 1) + "%");
const rate = (v) =>
  v == null ? "—" : v >= 1000 ? fmt(v / 1000, 2) + " kH/s" : fmt(v, 1) + " H/s";
const date = (t) => (t ? new Date(t * 1000).toLocaleString() : "—");
const icon = (name) =>
  `<svg aria-hidden="true"><use href="/assets/icons.svg#${name}"/></svg>`;
const dot = (cls) => `<i class="dot ${cls}"></i>`;
const titles = {
  active: "Active",
  inactive: "Inactive",
  unavailable: "Unavailable",
};
const stat = (name, value) =>
  `<div class="stat"><span>${name}</span><b>${value}</b></div>`;
const error = (message = "") => {
  $("#failure").hidden = !message;
  $("#failure").textContent = message;
};
const metrics = {
  rate: "Hashrate",
  availability: "Availability",
  daily: "Estimated XMR / day",
  usd: "Estimated USD / day",
  credited: "Cumulative XMR",
};
let tab,
  data,
  points = [],
  period = "24h",
  requestId = 0,
  cursor,
  editing = false;
async function api(path, body) {
  const res = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Project-XMR": "1" },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (res.status === 401) {
    location.replace("/login");
    throw Error("Session expired");
  }
  if (!res.ok) throw Error("Request failed (" + res.status + ")");
  return res.json();
}
function card(title, symbol, value, note, spark = "") {
  return `<article class="card panel"><div class="key">${icon(symbol)}${title}</div><div class="figure">${value}</div><div class="foot">${note}</div>${spark ? `<svg class="spark" viewBox="0 0 100 34" data-field="${spark}" aria-hidden="true"></svg>` : ""}</article>`;
}
function cards() {
  const d = data,
    day = d.estimates.day;
  const count = (status) => d.workers.filter((w) => w.status === status).length;
  const active = count("active"),
    inactive = count("inactive"),
    missing = count("unavailable");
  const unit = (v) => fmt(v, 6) + " <small>XMR</small>";
  const price = (v) => (v == null || d.price == null ? "—" : usd(v * d.price));
  const unpaid = card("Unpaid balance", "wallet", unit(d.due), price(d.due));
  const estimate = card(
    "Est. daily revenue",
    "trend",
    usd(day.usd),
    fmt(day.xmr, 7) + " XMR",
    "daily",
  );
  const health = `<span class="good">${dot("good")}${active} active</span><span class="bad">${dot("bad")}${inactive} inactive</span>`;
  $("#cards").innerHTML =
    tab === "earnings"
      ? card(
          "Total credited",
          "xmr",
          unit(d.mined),
          usd(d.mined_usd),
          "credited",
        ) +
        unpaid +
        card(
          "Historical payouts",
          "wallet",
          unit(d.paid),
          fmt(d.transactions) + " transactions",
        ) +
        estimate
      : card(
          "Combined hashrate",
          "pulse",
          rate(d.rate).replace(" ", " <small>") +
            (d.rate == null ? "" : "</small>"),
          "Avg. " + rate(d.average),
          "rate",
        ) +
        card(
          "Known workers",
          "cpu",
          fmt(d.workers.length) +
            (missing ? ` <small>${missing} unavailable</small>` : ""),
          health,
        ) +
        unpaid +
        estimate;
  $("#count").textContent = d.workers.length;
  const shareTotal =
    d.accepted == null || d.rejected == null ? null : d.accepted + d.rejected;
  const success = shareTotal ? (100 * d.accepted) / shareTotal : null;
  $("#side").innerHTML =
    tab === "earnings"
      ? "<h2>Network &amp; costs</h2>" +
        stat("Difficulty", fmt(d.difficulty)) +
        stat("Block reward", fmt(d.reward, 6) + " XMR") +
        stat("Pool fee", fmt(d.fee, 2) + "%") +
        stat("Power / kWh", usd(d.cost)) +
        stat("Est. daily net", usd(day.net)) +
        "<p>Total credited is paid plus unpaid XMR. USD values use the latest quote.</p>"
      : `<h2>Share quality</h2>
     <div class="donut"><svg class="ring" viewBox="0 0 120 120" aria-hidden="true">
     <circle cx="60" cy="60" r="53" stroke="${success == null ? "#333" : "#ff5364"}" fill="none" stroke-width="8"/>
     <circle cx="60" cy="60" r="53" stroke="#36df96" fill="none" stroke-width="8" pathLength="100" stroke-dasharray="${success ?? 0} 100"/></svg>
     <div><strong>${success == null ? "—" : fmt(success, 2) + "%"}</strong><p>Acceptance rate</p></div></div>` +
        stat(dot("good") + "Accepted shares", fmt(d.accepted)) +
        stat(dot("bad") + "Rejected shares", fmt(d.rejected));
}
function workers() {
  const selected = $("#filter").value;
  $("#workerRows").innerHTML =
    data.workers
      .filter((w) => !selected || w.status === selected)
      .map(
        (w) => `<tr>
    <td><button class="workerName" data-name="${w.name}">${icon("cpu")}${w.name}</button></td>
    <td><span class="badge ${w.status}">${dot("")}${titles[w.status]}</span></td>
    <td>${rate(w.rate)}</td><td>${fmt(w.accepted)}</td><td>${fmt(w.rejected)}</td>
    <td>${pct(w.availability)}</td><td>${date(w.last)}</td></tr>`,
      )
      .join("") || '<tr><td colspan="7">No workers with this status</td></tr>';
}
function financials(rows,currency="USD") {
  const money=n=>currency==="INR"&&n!=null?n.toLocaleString("en-IN",{style:"currency",currency}):usd(n);
  const labels = {
    hour: "Hourly",
    day: "Daily",
    week: "Weekly",
    month: "Monthly",
    year: "Annual",
  };
  return (
    `<table><thead><tr><th>Period</th><th>XMR</th><th>Revenue</th><th>Electricity</th><th>Net profit</th></tr></thead>
    <tbody>` +
    Object.entries(rows)
      .map(
        ([key, r]) => `<tr><td>${labels[key]}</td><td>${fmt(r.xmr, 9)}</td>
    <td>${money(r.inr??r.usd)}</td><td>${money(r.electricity)}</td><td><span class="${r.net == null ? "" : r.net < 0 ? "bad" : "good"}">${money(r.net)}</span></td></tr>`,
      )
      .join("") +
    "</tbody></table>"
  );
}
function earnings() {
  $("#returns").innerHTML = financials(data.estimates);
  $("#payments").innerHTML =
    data.payments
      .map(
        (r) =>
          `<tr><td>${date(r.ts)}</td><td>${r.tx}</td><td>${fmt(r.xmr, 12)} XMR</td></tr>`,
      )
      .join("") || '<tr><td colspan="3">No recorded payouts</td></tr>';
  const reconciliation = {
    matched: "Saved count and total match the pool.",
    incomplete: "Payment history is incomplete.",
    conflict: "Stored payments conflict with pool records. Review the CSV.",
    unavailable: "Pool totals are unavailable for comparison.",
  };
  $("#paymentNote").textContent =
    `Showing ${data.payments.length} of ${data.stored} saved transactions. ${reconciliation[data.payout_reconciliation]} CSV includes all saved payouts. Pool records do not verify on-chain confirmations.`;
}
function scenarioDefaults() {
  if (!data) return;
  const values = {
    computers: data.workers.length,
    per_worker: data.average?.toFixed(2),
    combined: data.rate,
    currency:"USD",hours: 24,
    price: data.price,
    difficulty: data.difficulty,
    reward: data.reward,
    fee: data.fee,
    watts: data.watts,
    cost: data.cost,
  };
  for (const [key, value] of Object.entries(values))
    $("#scenario").elements[key].value = value ?? "";
  $("#result").hidden = true;
  $("#calcError").textContent = "";
  editing = false;
}
$("#scenario").oninput = (e) => {
  editing = true;
  if(e.target.name==="currency"){
    for(const key of ["price","cost"]) $("#scenario").elements[key].value="";
  }
  if (["computers", "per_worker"].includes(e.target.name))
    $("#scenario").elements.combined.value = "";
  $("#result").hidden = true;
};
$("#scenario").onsubmit = async (e) => {
  e.preventDefault();
  editing = true;
  const payload = Object.fromEntries(
    [...new FormData(e.currentTarget)].map(([k, v]) => [
      k,
      k==="currency"?v:v === "" ? null : Number(v),
    ]),
  );
  try {
    const result = await api("calculate", payload);
    $("#scenarioTitle").textContent =
      "Projected returns at " + rate(result.rate)+" · Break-even "+(result.break_even==null?"—":fmt(result.break_even,5)+" "+result.currency+"/kWh");
    $("#scenarioTable").innerHTML = financials(result.periods,result.currency);
    $("#calcError").textContent = "";
    $("#result").hidden = false;
  } catch {
    $("#calcError").textContent = "Check input ranges and connectivity.";
  }
};
function line(series, x, y, fill, id, color = "#eac478") {
  let trace = "",
    strokes = "",
    areas = "",
    dots = "",
    start = null;
  series.forEach((v, i) => {
    if (v == null) return;
    if (start == null) start = i;
    trace += (start === i ? "M" : "L") + x(i) + "," + y(v);
    if (series[i + 1] == null) {
      if (i === start)
        dots += `<circle cx="${x(i)}" cy="${y(v)}" r="2" fill="${color}"/>`;
      strokes += trace;
      areas += trace + `L${x(i)} ${fill}L${x(start)} ${fill}Z`;
      trace = "";
      start = null;
    }
  });
  return `<defs><linearGradient id="${id}" x1="0" x2="0" y1="0" y2="1"><stop stop-color="${color}" stop-opacity=".28"/><stop offset="1" stop-color="${color}" stop-opacity=".01"/></linearGradient></defs>
  <path d="${areas}" fill="url(#${id})"/>${dots}<path d="${strokes}" fill="none" stroke="${color}" stroke-linejoin="round" stroke-width="1.8"/>`;
}
function showChart() {
  if (!points.length || tab === "calculator") return;
  const metric = $("#metric").value;
  const format = (v) =>
    metric === "rate"
      ? rate(v)
      : metric === "availability"
        ? pct(v)
        : metric === "usd"
          ? usd(v)
          : fmt(v, 6);
  const series = points.map((p) => p[metric]);
  const comparison = points.map((p) => p.other?.[metric]);
  const valid = series.concat(comparison).filter((v) => v != null);
  const svg = $("#chart"),
    width = svg.clientWidth,
    height = svg.clientHeight;
  if (!width) return;
  const left = metric === "daily" || metric === "credited" ? 70 : 60,
    right = width - 10,
    bottom = height - 26;
  const max = Math.max(...valid),
    min = Math.min(...valid);
  const margin = Math.max((max - min) * 0.15, max * 0.025, 1e-8);
  const lo = metric === "availability" ? 0 : Math.max(0, min - margin),
    hi = metric === "availability" ? 1 : max + margin;
  const x = (i) => left + ((right - left) * i) / (points.length - 1),
    y = (v) => bottom - ((bottom - 12) * (v - lo)) / (hi - lo);
  let content = "";
  $("#tooltip").hidden = true;
  $("#chartInfo").textContent = valid.length ? "Peak " + format(max) : "";
  if (valid.length) {
    for (let i = 0; i <= 4; i++) {
      const v = lo + ((hi - lo) * i) / 4;
      content += `<text x="0" y="${y(v) + 4}">${format(v)}</text><path stroke="#343434" stroke-dasharray="4 5" d="M${left} ${y(v)}H${right}"/>`;
    }
    const ticks = width > 600 ? 6 : 3;
    for (let i = 0; i <= ticks; i++) {
      const idx = Math.round(((points.length - 1) * i) / ticks);
      const t = new Date(points[idx].ts * 1000);
      const label =
        period === "24h"
          ? t.toLocaleTimeString("en-GB", {
              hour: "2-digit",
              minute: "2-digit",
            })
          : t.toLocaleDateString("en-US", { month: "short", day: "numeric" });
      content += `<text x="${x(idx)}" y="${height - 2}" text-anchor="${i === ticks ? "end" : "middle"}">${label}</text>`;
    }
    content += line(series, x, y, bottom, "mainFill");
    if ($("#compare").value)
      content += line(comparison, x, y, bottom, "otherFill", "#36df96");
  } else
    content = `<text x="50%" y="50%" text-anchor="middle">No readings for this period</text>`;
  svg.innerHTML = content + '<g id="cursor"></g>';
  const inspect = (i) => {
    cursor = Math.min(points.length - 1, Math.max(0, i));
    const pos = x(cursor),
      value = series[cursor];
    $("#cursor").innerHTML =
      `<path stroke="#aaa" stroke-dasharray="3 3" d="M${pos} 10V${bottom}"/>` +
      (value == null
        ? ""
        : `<circle cx="${pos}" cy="${y(value)}" r="4" fill="#eac478" stroke="black"/>`);
    const tip = $("#tooltip");
    tip.hidden = false;
    tip.textContent =
      date(points[cursor].ts) +
      " · " +
      format(value) +
      ($("#compare").value ? " / " + format(comparison[cursor]) : "");
    tip.style.left =
      Math.max(0, Math.min(width - tip.offsetWidth, pos + 6)) + "px";
  };
  svg.onpointermove = (e) =>
    inspect(
      Math.round(
        ((e.clientX - svg.getBoundingClientRect().left - left) /
          (right - left)) *
          (points.length - 1),
      ),
    );
  svg.onpointerleave = () => {
    $("#tooltip").hidden = true;
    $("#cursor").replaceChildren();
  };
  $("#plot").onkeydown = (e) => {
    if (e.key.startsWith("Arrow")) {
      e.preventDefault();
      inspect((cursor ?? points.length) + (e.key === "ArrowRight" ? 1 : -1));
    }
  };
  $$(".spark").forEach((el) => {
    el.replaceChildren();
    if ($("#worker").value) return;
    const values = points.map((p) => p[el.dataset.field]).slice(-45);
    const usable = values.filter((v) => v != null);
    const max = Math.max(...usable),
      min = Math.min(...usable);
    if (usable.length > 1 && max !== min)
      el.innerHTML = line(
        values,
        (i) => (100 * i) / (values.length - 1),
        (v) => 30 - (26 * (v - min)) / (max - min),
        34,
        "fill" + el.dataset.field,
      );
  });
}
async function history() {
  const id = ++requestId;
  if (tab === "calculator") return;
  const worker = $("#worker").value;
  const compare = $("#compare");
  const prior = compare.value;
  compare.hidden = !worker || data.workers.length < 2;
  compare.innerHTML =
    '<option value="">Compare with…</option>' +
    data.workers
      .filter((w) => w.name !== worker)
      .map((w) => `<option>${w.name}</option>`)
      .join("");
  if (worker && prior !== worker) compare.value = prior;
  const second = compare.value;
  $("#workerCsv").href = "/api/export/workers?window=" + period;
  $("#accountCsv").href = "/api/export/account?window=" + period;
  $("#chartTitle").textContent =
    tab === "earnings" ? "Revenue history" : worker || "Performance history";
  try {
    const query = (name) =>
      api("history?window=" + period + (name ? "&worker=" + name : ""));
    const [rows, others] = await Promise.all([
      query(worker),
      second ? query(second) : [],
    ]);
    if (id !== requestId) return;
    const byTime = new Map(others.map((p) => [p.ts, p]));
    points = rows.map((row) => ({ ...row, other: byTime.get(row.ts) }));
    cursor = null;
    showChart();
  } catch {
    if (id === requestId) {
      points = [];
      $("#chart").replaceChildren();
      $("#tooltip").hidden = true;
      $("#chartInfo").textContent = "";
      error("Could not load chart history.");
    }
  }
}
function route() {
  const next = location.hash.slice(1);
  tab = ["workers", "earnings", "calculator"].includes(next)
    ? next
    : "overview";
  $$("nav a").forEach((a) =>
    a.classList.toggle("active", a.hash === "#" + tab),
  );
  $("#workerPanel").hidden = !["overview", "workers"].includes(tab);
  $("#earnings").hidden = tab !== "earnings";
  $("#calculator").hidden = tab !== "calculator";
  $("#historyArea").hidden = $("#cards").hidden = tab === "calculator";
  $("#worker").hidden = tab !== "workers";
  const keys =
    tab === "earnings"
      ? ["daily", "usd", "credited"]
      : ["rate", "availability"];
  $("#metric").innerHTML = keys
    .map((k) => `<option value="${k}">${metrics[k]}</option>`)
    .join("");
  if (tab !== "workers") $("#worker").value = "";
  if (data) {
    cards();
    history();
  }
}
async function refresh() {
  try {
    data = await api("summary");
    error();
    $("#mode").hidden = !data.demo;
    $("#price").textContent = usd(data.price);
    $("#sync").textContent = "Last poll · " + date(data.ts);
    $("#source").textContent =
      (data.demo ? "Simulated data" : "MoneroOcean · CoinGecko") +
      "  /  " +
      date(data.ts);
    $("#warning").hidden = !data.issues.length;
    $("#warning").textContent = "Data warnings · " + data.issues.join(", ");
    const current = $("#worker").value;
    $("#worker").innerHTML =
      '<option value="">All workers</option>' +
      data.workers.map((w) => `<option>${w.name}</option>`).join("");
    $("#worker").value = current;
    cards();
    workers();
    earnings();
    if (!editing) scenarioDefaults();
    await history();
  } catch {
    error("Monitor unreachable. Any displayed readings may be stale.");
  }
}
$("#workerRows").onclick = (e) => {
  const name = e.target.closest("button")?.dataset.name;
  if (!name) return;
  $("#worker").value = name;
  if (tab !== "workers") location.hash = "workers";
  else history();
  $("#historyArea").scrollIntoView();
};
$("#filter").onchange = workers;
$("#metric").onchange = showChart;
$("#worker").onchange = history;
$("#compare").onchange = history;
$("#reset").onclick = scenarioDefaults;
$("#refresh").onclick = refresh;
$("#logout").onclick = async () => {
  try {
    await api("logout", {});
    location.replace("/login");
  } catch {
    error("Sign out failed. Check your connection.");
  }
};
$$(".range button").forEach(
  (b) =>
    (b.onclick = () => {
      period = b.dataset.window;
      $$(".range button").forEach((item) =>
        item.classList.toggle("selected", item === b),
      );
      history();
    }),
);
window.addEventListener("hashchange", route);
new ResizeObserver(showChart).observe($("#plot"));
route();
refresh();
setInterval(() => {
  if (!document.hidden) refresh();
}, 60000);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) refresh();
});
