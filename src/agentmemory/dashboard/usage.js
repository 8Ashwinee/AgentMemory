function usageTotals(rows) {
  const total = {calls: 0, reduced: 0, before: 0, sent: 0};
  for (const row of rows) {
    total.calls += row.calls;
    total.reduced += row.reduced;
    total.before += row.before_bytes;
    total.sent += row.sent_bytes;
  }
  total.saved = total.before - total.sent;
  return total;
}

function estimatedTokens(bytes) {
  return Math.round(bytes / 4);
}

function usageBreakdown(rows, key) {
  const table = element("table", "", "usage reportTable");
  const heading = element("tr");
  const label = key === "day" ? "Day (UTC)" : "MCP tool";
  const wrapper = element("div");
  const body = element("tbody");
  const controls = element("footer");
  const count = element("span");
  const back = element("button", "Previous");
  const next = element("button", "Next");
  const search = element("input");
  search.type = "search";
  search.placeholder = key === "day" ? "Filter dates" : "Filter tools";
  search.setAttribute("aria-label",search.placeholder);
  controls.append(count, back, next);
  table.createTHead().append(heading);
  table.append(body);
  const groups = new Map();
  for (const row of rows) {
    if (!groups.has(row[key])) groups.set(row[key], []);
    groups.get(row[key]).push(row);
  }
  const data = Array.from(groups, ([name, entries]) => {
    const total = usageTotals(entries);
    return [name, total.calls, total.sent, estimatedTokens(total.saved)];
  });
  let offset = 0;
  let sort = 0;
  let direction = key === "day" ? -1 : 1;
  function update() {
    const term = search.value.toLowerCase().trim();
    const matches = data.filter(([name])=>name.toLowerCase().includes(term));
    matches.sort((a,b)=>direction * (sort ? a[sort]-b[sort] : a[0].localeCompare(b[0])));
    body.replaceChildren();
    for (const values of matches.slice(offset,offset+pageSize)) {
      const row = body.insertRow();
      values.forEach((value,index)=>row.insertCell().textContent = index === 2 ? formatBytes(value) : value);
    }
    for (const th of heading.cells) {
      th.setAttribute("aria-sort", th.cellIndex !== sort ? "none" : direction === 1 ? "ascending" : "descending");
    }
    back.disabled = !offset;
    next.disabled = offset + pageSize >= matches.length;
    count.textContent = matches.length ? (offset+1) + "–" + Math.min(offset+pageSize,matches.length) + " of " + matches.length : "No matches";
  }
  for (const title of [label,"Calls","Sent","Est. saved"]) {
    const cell = element("th");
    const button = element("button",title);
    button.onclick = () => {
      direction = sort === cell.cellIndex ? -direction : -1;
      sort = cell.cellIndex;
      offset = 0;
      update();
    };
    cell.append(button);
    heading.append(cell);
  }
  search.oninput = () => { offset = 0; update(); };
  back.onclick = () => { offset -= pageSize; update(); };
  next.onclick = () => { offset += pageSize; update(); };
  if (data.length > 1) wrapper.append(search);
  wrapper.append(table);
  if (data.length > pageSize) wrapper.append(controls);
  update();
  return wrapper;
}

function downloadUsage(rows) {
  const lines = ["day_utc,tool,calls,reduced,before_bytes,sent_bytes,saved_bytes,estimated_tokens_sent,estimated_tokens_saved"];
  for (const row of rows) {
    const saved = row.before_bytes - row.sent_bytes;
    lines.push([row.day, row.tool, row.calls, row.reduced, row.before_bytes, row.sent_bytes,
      saved, estimatedTokens(row.sent_bytes), estimatedTokens(saved)].join(","));
  }
  const link = element("a");
  link.download = "agentmemory-usage.csv";
  link.href = URL.createObjectURL(new Blob([lines.join("\r\n") + "\r\n"], {type: "text/csv;charset=utf-8"}));
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}

function renderUsage(report) {
  if (!report.git) {
    surface.append(element("h3","Git project required"),element("p", "MCP uses Git project identity. Open the dashboard from the worktree without --project to view its usage."));
    return;
  }
  const period = element("select");
  period.setAttribute("aria-label", "Report period");
  for (const days of [1, 7, 30, report.days]) {
    period.add(new Option(days === 1 ? "Today" : "Last " + days + " days", days));
  }
  period.value = "7";
  const download = element("button", "Download CSV");
  const toolbar = element("div", "", "reportTools");
  toolbar.append(period, download);
  const body = element("div");
  body.setAttribute("aria-live", "polite");
  surface.append(toolbar, body);

  function update() {
    const start = new Date(report.today + "T00:00:00Z");
    start.setUTCDate(start.getUTCDate() - Number(period.value) + 1);
    const cutoff = start.toISOString().slice(0, 10);
    const rows = report.rows.filter(row => row.day >= cutoff);
    body.replaceChildren();
    download.disabled = !rows.length;
    download.onclick = () => downloadUsage(rows);
    if (!rows.length) {
      body.append(element("h3", "No usage in this period"),
        element("p", "Try a longer period or run a memory search from a connected agent. Reopen Usage to refresh."));
      return;
    }
    const total = usageTotals(rows);
    const percent = total.before ? (100 * total.saved / total.before).toFixed(1) : "0";
    const saved = estimatedTokens(total.saved).toLocaleString("en-US");
    const sent = estimatedTokens(total.sent).toLocaleString("en-US");
    const comparison = element("div", "", "comparison");
    for (const [label, bytes] of [["Before budget", total.before], ["Sent", total.sent]]) {
      const bar = element("progress");
      bar.max = Math.max(total.before, total.sent, 1);
      bar.value = bytes;
      bar.setAttribute("aria-label", label + " in bytes");
      comparison.append(element("span", label), bar, element("strong", formatBytes(bytes)));
    }
    body.append(element("strong", saved, "savedTokens"), element("span", "Estimated tokens saved"),
      element("p", sent + " estimated tokens sent across " + total.calls + " successful calls."),
      comparison, element("p", formatBytes(total.saved) + " saved (" + percent + "%). " +
        total.reduced + (total.reduced === 1 ? " response" : " responses") + " shortened by the context budget.", "meta"),
      element("h3", "By tool"), usageBreakdown(rows, "tool"),
      element("h3", "Daily usage"), usageBreakdown(rows, "day"),
      element("p", "Estimates use 4 UTF-8 bytes per token and round each total separately. Only MCP response text is measured. Provider billing and prompt tokens are outside this report.", "meta"));
  }
  period.onchange = update;
  update();
}

async function showUsage() {
  surface.replaceChildren();
  const current = generation;
  surface.append(element("p", "Loading local report…"));
  try {
    const report = await api("usage");
    if (current !== generation) return;
    surface.replaceChildren();
    renderUsage(report);
  } catch (error) {
    if (current === generation) surface.replaceChildren(element("p", "Could not load usage. " + error.message));
  }
};
