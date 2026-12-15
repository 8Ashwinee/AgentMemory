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

function renderStorage(data) {
  detail.replaceChildren(usageTable(data.usage));
  detail.append(element("p", "Selected project only. Sizes cover text and vectors, including archived decisions.", "meta"));
  const create = element("button", "Create project backup", "primary");
  create.disabled = !Object.values(data.usage).some(item => item.count);
  create.onclick = () => storageAction("backups", {});
  detail.append(create);
  const result = element("div");
  result.id = "storageResult";
  result.setAttribute("role", "status");
  detail.append(result);
  detail.append(element("h3", "Local backups"));
  if (!data.backups.length) detail.append(element("p", "No backups for this project yet."));
  detail.append(element("p", data.directory, "location"));
  for (const snapshot of data.backups) {
    const row = element("div", "", "backup");
    const info = element("span", new Date(snapshot.created * 1000).toLocaleString());
    info.append(element("small", formatBytes(snapshot.bytes) + " / " + snapshot.id.slice(0, 8)));
    const restore = element("button", "Restore copy");
    restore.onclick = () => storageAction("backups/restore", {id: snapshot.id});
    row.append(info, restore);
    detail.append(row);
  }
}

async function storageAction(route, fields) {
  const current = revision;
  const controls = detail.querySelectorAll("button");
  for (const button of controls) button.disabled = true;
  $("#message").textContent = "";
  const result = $("#storageResult");
  if (result) result.textContent = "Working…";
  try {
    const data = await api(route, fields);
    if (revision !== current) return;
    if (data.path) {
      result.replaceChildren(element("h3", "Restored to a new file"), element("p", data.path, "location"),
        element("p", "The original database is still active. Open the copy with dashboard --db and the same project settings.", "meta"));
    } else {
      renderStorage(data);
      if (fields) $("#storageResult").textContent = "Project backup created.";
    }
  } catch (error) {
    if (revision !== current) return;
    if (result) result.textContent = "";
    else detail.replaceChildren();
    $("#message").textContent = error.message;
  } finally {
    for (const button of controls) button.disabled = false;
  }
}

$("#storage").onclick = () => {
  openPanel("Storage & backups", false);
  detail.append(element("p", "Reading storage usage…"));
  storageAction("storage");
};
