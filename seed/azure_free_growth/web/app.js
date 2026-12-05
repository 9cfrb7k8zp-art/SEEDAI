const apiBase = (window.SEED_CONFIG && window.SEED_CONFIG.apiBaseUrl) || "";

async function getJson(path) {
  const response = await fetch(apiBase + path, {
    method: "GET",
    credentials: "include",
    headers: { "Accept": "application/json" }
  });
  if (!response.ok) throw new Error("SEED API returned HTTP " + response.status);
  return response.json();
}

function setText(id, value) {
  const element = document.getElementById(id);
  if (element) element.textContent = value;
}

function renderModels(models) {
  const body = document.getElementById("modelRows");
  body.replaceChildren();
  if (!Array.isArray(models) || models.length === 0) {
    body.innerHTML = '<tr><td colspan="5" class="empty">No model identities registered yet.</td></tr>';
    return;
  }
  for (const model of models) {
    const row = document.createElement("tr");
    const values = [
      model.model_id || "—",
      model.eden_id || "—",
      model.container_app_id || "Not placed",
      model.health || "Unknown",
      model.last_event_at || "—"
    ];
    for (const value of values) {
      const cell = document.createElement("td");
      cell.textContent = String(value);
      row.appendChild(cell);
    }
    body.appendChild(row);
  }
}

function renderEvents(events) {
  const target = document.getElementById("eventRows");
  target.replaceChildren();
  if (!Array.isArray(events) || events.length === 0) {
    target.innerHTML = '<p class="empty">No events recorded yet.</p>';
    return;
  }
  for (const item of events.slice(0, 20)) {
    const node = document.createElement("div");
    node.className = "event";
    const title = document.createElement("strong");
    title.textContent = (item.event_type || "SEED event") + " · " + (item.model_id || "system");
    const detail = document.createElement("small");
    detail.textContent = (item.occurred_at || "") + " · trace " + (item.trace_id || "unassigned");
    node.append(title, detail);
    target.appendChild(node);
  }
}

async function refresh() {
  try {
    const summary = await getJson("/api/eden/summary");
    setText("connectionState", "SEED server connected");
    setText("edenCount", summary.eden_count ?? "—");
    setText("modelCount", summary.model_count ?? "—");
    setText("eventCount", summary.event_count ?? "—");
    setText("proposalCount", summary.learning_proposals_pending ?? "—");
    setText("cosmosUsage", (summary.cosmos_storage_gb ?? 0) + " / 25 GB");
    setText("ruUsage", (summary.cosmos_ru_limit ?? 1000) + " RU/s shared");
    setText("containerUsage", summary.container_apps_status || "Scale-to-zero");
    setText("costUsage", summary.month_to_date_cost ?? "Not reported");
    const usage = Math.max(0, Math.min(100, Number(summary.cosmos_storage_percent || 0)));
    document.getElementById("cosmosBar").style.width = usage + "%";
    const results = await Promise.all([
      getJson("/api/eden/models"),
      getJson("/api/eden/events?limit=20")
    ]);
    renderModels(results[0].items || results[0]);
    renderEvents(results[1].items || results[1]);
  } catch (error) {
    setText("connectionState", "Server connection pending");
    setText("ownerInputStatus", error.message);
  }
}

refresh();
