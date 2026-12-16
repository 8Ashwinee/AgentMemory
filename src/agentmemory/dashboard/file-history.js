async function fileHistory(host, path) {
  host.textContent = "Reading file history…";
  try {
    const data = await api("git/lineage", {path});
    host.replaceChildren(element("h3","File history"));
    for (const move of data.lineage) {
      host.append(element("p", move.previous_path + " → " + move.path + " · " + move.commit.slice(0,10)));
    }
    if (data.created) host.append(element("p", "Created · " + data.created.slice(0,10), "meta"));
    if (!data.complete) host.append(element("p", "History stops at " + data.stop + ".", "meta"));
  } catch { host.textContent = "File history unavailable. Refresh the scan."; }
}
