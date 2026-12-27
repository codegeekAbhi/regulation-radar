const byId = id => document.getElementById(id);
const lanes = ["Act Now", "Plan Ahead", "Monitor", "Park It"];
const fields = ["jurisdiction", "risk_level", "enforcement_timeline", "affected_product_area"];
const areas = ["Ad targeting", "Consent UI", "Data collection", "Model training", "First-party data", "Transparency obligations", "Enforcement"];

function element(tag, text, className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  return node;
}

function card(item) {
  const node = element("article", "");
  node.append(element("span", item.quadrant + " / " + item.risk_score + "/10", "tag"),
    element("h2", item.title),
    element("p", [item.regulation_name, item.jurisdiction, item.enforcement_timeline].filter(Boolean).join(" / "), "meta"),
    element("p", item.affected_product_area, "meta"),
    element("p", item.summary),
    element("h3", "Suggested next step"),
    element("p", item.action));
  const citation = element("p", [item.source, item.published].filter(Boolean).join(" / "), "meta");
  if (/^https?:\/\//i.test(item.link)) {
    const anchor = element("a", "Read source");
    anchor.href = item.link;
    anchor.target = "_blank";
    anchor.rel = "noopener noreferrer";
    citation.append(" / ", anchor);
  }
  node.append(citation);
  if (view === "signals") {
    const brief = element("a", "Open PM brief");
    brief.href = briefUrl(item);
    node.append(brief);
  }
  return node;
}

const view = document.body.dataset.view;

function briefUrl(item) {
  return "briefs.html?" + new URLSearchParams({ signal: item.link || item.title });
}

function showOverview(signals) {
  const overview = byId("overview");
  for (const [name, total] of [
    ["All signals", signals.length],
    ["Act Now", signals.filter(item => item.quadrant.endsWith("Act Now")).length],
    ["Plan Ahead", signals.filter(item => item.quadrant.endsWith("Plan Ahead")).length],
  ]) {
    const stat = element("a", "", "overview-stat");
    stat.href = name === "All signals" ? "signals.html" : "signals.html?" + new URLSearchParams({ lane: name });
    stat.append(element("strong", String(total)), element("span", name));
    overview.append(stat);
  }
  const laneRank = item => lanes.findIndex(name => item.quadrant.endsWith(name));
  const prioritized = [...signals].sort((a, b) =>
    laneRank(a) - laneRank(b) || b.risk_score - a.risk_score).slice(0, 3);
  const list = byId("priority-list");
  for (const item of prioritized) {
    const row = element("article", "", "priority-row");
    const heading = element("h3", "");
    const link = element("a", item.title);
    link.href = briefUrl(item);
    heading.append(link);
    const context = element("p", [item.jurisdiction, item.affected_product_area].filter(Boolean).join(" / "), "meta");
    const description = element("div", "");
    description.append(heading, context);
    row.append(description, element("p", item.quadrant + " / " + item.risk_score + "/10", "meta"));
    list.append(row);
  }
  if (!prioritized.length) list.append(element("p", "No signals in the current snapshot."));
}

function showBriefs(signals) {
  if (!signals.length) {
    byId("freshness").textContent += ". No signals are available to brief.";
    return;
  }
  const picker = byId("brief-signal");
  const requested = new URLSearchParams(location.search).get("signal");
  for (const [index, item] of signals.entries()) {
    picker.append(new Option(item.title, String(index)));
  }
  const found = signals.findIndex(item => (item.link || item.title) === requested);
  picker.value = String(Math.max(0, found));
  const detail = byId("brief-detail");
  const status = byId("copy-status");
  function renderBrief() {
    detail.replaceChildren(card(signals[Number(picker.value)]));
    transitionIn(detail);
    status.textContent = "";
  }
  picker.addEventListener("change", renderBrief);
  byId("copy-brief").addEventListener("click", async () => {
    const item = signals[Number(picker.value)];
    const draft = [
      item.title,
      [item.quadrant, item.risk_score + "/10", item.jurisdiction, item.enforcement_timeline].filter(Boolean).join(" / "),
      "Product area: " + item.affected_product_area,
      "Product impact: " + item.summary,
      "Suggested next step: " + item.action,
      "Source: " + [item.source, item.link].filter(Boolean).join(" — "),
    ].join("\n");
    try {
      await navigator.clipboard.writeText(draft);
      status.textContent = "Brief copied.";
    } catch {
      status.textContent = "Clipboard unavailable. You can select and copy the brief above.";
    }
  });
  document.querySelector(".brief-panel").hidden = false;
  renderBrief();
}

const reduced = matchMedia("(prefers-reduced-motion: reduce)");
let active;
let animate;
function transitionIn(node) {
  if (!animate || reduced.matches) return;
  active?.stop();
  active = animate(node, { opacity: [0.65, 1], transform: ["translateY(6px)", "translateY(0)"] }, { duration: 0.2 });
}

function motionPreferences() {
  active?.stop();
  if (reduced.matches) document.querySelector(".sweep")?.getAnimations().forEach(effect => effect.finish());
}
reduced.addEventListener("change", motionPreferences);
window.addEventListener("pagehide", () => active?.stop());

if (!reduced.matches && view === "home") {
  import("https://cdn.jsdelivr.net/npm/animejs@4.2.2/waapi/+esm").then(({ waapi }) => {
    if (reduced.matches) return;
    const sweep = waapi.animate(".sweep", { rotate: ["-145deg", "0deg"], duration: 1450, ease: "outCubic" });
    window.addEventListener("pagehide", () => sweep.revert(), { once: true });
  }).catch(() => {});
}
if (!reduced.matches && view !== "home") {
  import("https://cdn.jsdelivr.net/npm/motion@12.23.24/mini/+esm").then(module => {
    animate = module.animate;
  }).catch(() => {});
}

try {
  const response = await fetch("signals.json", { cache: "no-cache" });
  if (!response.ok) throw Error("No snapshot");
  const { updated, signals } = await response.json();
  for (const item of signals) {
    const raw = item.affected_product_area;
    const labels = Array.isArray(raw) ? raw : String(raw ?? "").replace(/^\[|\]$/g, "").split(",");
    item.affected_product_area = labels.map(label => String(label).trim().replace(/^['"]|['"]$/g, ""))
      .filter(Boolean).join(", ");
    item.quadrant = lanes.find(lane => item.quadrant?.endsWith(lane)) ?? item.quadrant ?? "";
  }
  byId("freshness").textContent = "Last updated " + new Date(updated).toLocaleString();
  if (view === "home") {
    showOverview(signals);
  } else if (view === "briefs") {
    showBriefs(signals);
  } else {
    const requestedLane = new URLSearchParams(location.search).get("lane");
    let lane = lanes.includes(requestedLane) ? requestedLane : "";
    const buttons = new Map();
    const filters = fields.map(id => [id, byId(id)]);
    for (const [id, select] of filters) {
      const values = id === "affected_product_area" ? areas : [...new Set(signals.map(item => item[id]).filter(Boolean))];
      for (const value of values.sort()) select.append(new Option(value, value));
    }
    for (const name of lanes) {
      const button = element("button", "");
      button.type = "button";
      button.addEventListener("click", () => {
        lane = lane === name ? "" : name;
        const url = new URL(location.href);
        if (lane) url.searchParams.set("lane", lane);
        else url.searchParams.delete("lane");
        history.replaceState(null, "", url);
        render();
        transitionIn(byId("signals"));
      });
      buttons.set(name, button);
      byId("matrix").append(button);
    }

    function render() {
      const query = byId("search").value.trim().toLowerCase();
      const matching = signals.filter(item =>
        filters.every(([id, input]) => !input.value || (id === "affected_product_area"
          ? item[id].toLowerCase().includes(input.value.toLowerCase()) : item[id] === input.value))
        && [item.title, item.regulation_name, item.affected_product_area].join(" ").toLowerCase().includes(query));
      for (const [name, button] of buttons) {
        const count = matching.filter(item => item.quadrant.endsWith(name)).length;
        button.replaceChildren(element("span", name), element("span", String(count)));
        button.setAttribute("aria-pressed", String(lane === name));
      }
      const visible = matching.filter(item => !lane || item.quadrant.endsWith(lane));
      byId("count").textContent = visible.length ? "Showing " + visible.length + " signals" : "No signals match these filters.";
      byId("signals").replaceChildren(...visible.map(card));
    }

    document.querySelector(".filters").hidden = false;
    document.querySelector(".filters").addEventListener("input", render);
    render();
  }
} catch {
  byId("freshness").textContent = "The scored snapshot is unavailable. Reload the page to retry.";
}
