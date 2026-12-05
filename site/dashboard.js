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
  node.append(element("span", item.quadrant + " · " + item.risk_score + "/10", "tag"),
    element("h2", item.title),
    element("p", [item.regulation_name, item.jurisdiction, item.enforcement_timeline].filter(Boolean).join(" · "), "meta"),
    element("p", item.affected_product_area, "meta"),
    element("p", item.summary),
    element("p", "Suggested next step: " + item.action));
  const citation = element("p", [item.source, item.published].filter(Boolean).join(" · "), "meta");
  if (/^https?:\/\//i.test(item.link)) {
    const anchor = element("a", "Read source ↗");
    anchor.href = item.link;
    anchor.target = "_blank";
    anchor.rel = "noopener noreferrer";
    citation.append(" · ", anchor);
  }
  node.append(citation);
  return node;
}

try {
  const response = await fetch("signals.json", { cache: "no-cache" });
  if (!response.ok) throw Error("No snapshot");
  const { updated, signals } = await response.json();
  byId("freshness").textContent = "Last updated " + new Date(updated).toLocaleString();
  let lane = "";
  const buttons = new Map();
  const filters = fields.map(id => [id, byId(id)]);
  for (const [id, select] of filters) {
    const values = id === "affected_product_area" ? areas : [...new Set(signals.map(item => item[id]).filter(Boolean))];
    for (const value of values.sort()) select.append(new Option(value, value));
  }
  for (const name of lanes) {
    const button = element("button", "");
    button.type = "button";
    button.addEventListener("click", () => { lane = lane === name ? "" : name; render(); });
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
} catch {
  byId("freshness").textContent = "No scored snapshot has been published yet.";
}
