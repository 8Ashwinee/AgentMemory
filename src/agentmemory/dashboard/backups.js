const usageLabels = {
  decisions: "Decisions",
  decision_revisions: "Revisions",
  session_checkpoints: "Checkpoints",
  error_memory: "Errors",
  decision_embeddings: "Cached vectors",
};

function formatBytes(bytes) {
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1048576) return (bytes / 1024).toFixed(1) + " KiB";
  return (bytes / 1048576).toFixed(2) + " MiB";
}

function usageTable(usage) {
  const table = element("table", "", "usage");
  const header = element("tr");
  for (const label of ["Content", "Records", "Size"]) header.append(element("th", label));
  table.append(header);
  for (const [key, label] of Object.entries(usageLabels)) {
    const item = usage[key] ?? {count: 0, bytes: 0};
    const row = element("tr");
    row.append(element("td", label), element("td", item.count), element("td", formatBytes(item.bytes)));
    table.append(row);
  }
  return table;
}

function scheduleControls(schedule, target = surface, onSave = storageAction) {
  if (!schedule) {
    target.append(element("p", "Schedule unavailable. Check schedule.db in the backup folder. Manual backups are still available.", "review"));
    return;
  }
  const row = element("div", "", "backup");
  const interval = element("select");
  interval.setAttribute("aria-label", "Automatic backup frequency");
  for (const [hours, label] of [[0, "Off"], [1, "Hourly"], [24, "Daily"], [168, "Weekly"]]) {
    interval.add(new Option(label, hours, false, hours === schedule.hours));
  }
  const apply = element("button", "Save schedule");
  apply.onclick = () => onSave("backups/schedule", {hours: Number(interval.value)});
  row.append(interval, apply);
  target.append(element("h3", "Automatic backups"), row);
  watchChanges(row);
  const date = seconds => new Date(seconds * 1000).toLocaleString();
  const note = element("p", "Runs while the dashboard or MCP server is active. Keeps the latest " +
    schedule.keep + " automatic copies. Manual backups stay until you remove them.", "meta");
  target.append(note);
  if (schedule.last) target.append(element("p", "Last automatic backup — " + date(schedule.last)));
  if (!schedule.hours) return;
  const messages = {
    empty: "Waiting for project records.",
    failed: "Backup failed. Check disk space and permissions.",
    rotation_failed: "Backup saved. Older copies could not be removed.",
  };
  if (messages[schedule.state]) target.append(element("p", messages[schedule.state], "review"));
  const next = schedule.due * 1000 <= Date.now() ? "Due now" : date(schedule.due);
  target.append(element("p", "Next attempt — " + next));
}

function renderStorage(data) {
  surface.replaceChildren(usageTable(data.usage));
  surface.append(element("p", "Selected project only. Sizes cover text and vectors, including archived decisions.", "meta"));
  const create = element("button", "Create project backup", "primary");
  create.disabled = !Object.values(data.usage).some(item => item.count);
  create.onclick = () => guard(() => storageAction("backups", {}));
  surface.append(create);
  const result = element("div");
  result.id = "storageResult";
  result.setAttribute("role", "status");
  surface.append(result);
  scheduleControls(data.schedule);
  surface.append(element("h3", "Local backups"));
  if (!data.backups.length) surface.append(element("p", "No backups for this project yet."));
  surface.append(element("p", data.directory, "location"));
  for (const snapshot of data.backups) {
    const row = element("div", "", "backup");
    const info = element("span", new Date(snapshot.created * 1000).toLocaleString());
    const type = snapshot.id.startsWith("auto-") ? "Automatic" : "Manual";
    info.append(element("small", type + " / " + formatBytes(snapshot.bytes) + " / " + snapshot.id.slice(-8)));
    const restore = element("button", "Restore copy");
    restore.onclick = () => ask("Restore a copy?", "A new database will be created. Your current project stays open.", "Restore copy", () => storageAction("backups/restore", {id: snapshot.id}));
    row.append(info, restore);
    surface.append(row);
  }
}

async function storageAction(route, fields) {
  const current = generation;
  const controls = surface.querySelectorAll("button:enabled, select:enabled");
  for (const button of controls) button.disabled = true;
  $("#notice").textContent = "";
  const result = $("#storageResult");
  if (result) result.textContent = "Working…";
  try {
    const data = await api(route, fields);
    if (generation !== current) return;
    if (data.path) {
      result.replaceChildren(element("h3", "Restored to a new file"), element("p", data.path, "location"),
        element("p", "The original database is still active. Open the copy with dashboard --db and the same project settings.", "meta"));
    } else {
      renderStorage(data);
      if (route === "backups") $("#storageResult").textContent = "Project backup created.";
      if (route === "backups/schedule") $("#storageResult").textContent = "Schedule saved.";
    }
  } catch (error) {
    if (generation !== current) return;
    if (result) result.textContent = "";
    else surface.replaceChildren();
    $("#notice").textContent = error.message;
  } finally {
    for (const button of controls) button.disabled = false;
  }
}
