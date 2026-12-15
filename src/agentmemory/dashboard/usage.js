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
  for (const field of [label, "Calls", "Sent", "Est. saved"]) {
    heading.append(element("th", field));
  }
  table.append(heading);
  const groups = new Map();
  for (const row of rows) {
    if (!groups.has(row[key])) groups.set(row[key], []);
    groups.get(row[key]).push(row);
  }
  for (const [name, entries] of groups) {
    const total = usageTotals(entries);
    const line = element("tr");
    for (const value of [name, total.calls, formatBytes(total.sent), estimatedTokens(total.saved)]) {
      line.append(element("td", value));
    }
    table.append(line);
  }
  return table;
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
    section("Git project required", "MCP uses Git project identity. Open the dashboard from the worktree without --project to view its usage.");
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
  detail.append(toolbar, body);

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
    const saved = estimatedTokens(total.saved).toLocaleString();
    const sent = estimatedTokens(total.sent).toLocaleString();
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

$("#usage").onclick = async () => {
  openPanel("Usage & token savings", false);
  const current = revision;
  detail.append(element("p", "Loading local report…"));
  try {
    const report = await api("usage");
    if (current !== revision) return;
    detail.replaceChildren();
    renderUsage(report);
  } catch (error) {
    if (current === revision) detail.replaceChildren(element("p", "Could not load usage. " + error.message));
  }
};
