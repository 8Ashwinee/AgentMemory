function checkpointChanges(checkpoint, latest) {
  const box = element("section", "", "gitDelta");
  box.setAttribute("aria-live", "polite");
  const loadDelta = async () => {
    box.replaceChildren(element("h3", "Since your last session"), element("p", "Comparing commits…", "meta"));
    try {
      const data = await api("git/checkpoint", {checkpoint_id: checkpoint.id});
      box.lastChild.remove();
      if (data.message) {
        box.append(element("p", data.message));
        return;
      }
      box.append(element("p", data.commit_count + " commits · " + data.changed_files +
        " changed files · " + data.affected_count + " affected decisions"));
      if (data.affected_count) box.append(element("p", "Check evidence for " +
        data.affected_decision_ids.map(id => "#" + id).join(", ") + ". A change alone does not invalidate a decision."));
      if (data.items.length) {
        const more = element("details");
        more.append(element("summary","View changes"));
        for (const f of data.items) more.append(element("p", f.change + " · " +
          (f.previous ? f.previous + " → " : "") + f.path, "meta"));
        box.append(more);
      }
      if (data.truncated || data.gaps.length) box.append(element("p","Limited results. Some files or decisions are omitted.","meta"));
    } catch {
      box.replaceChildren(element("p","Cannot compare this checkpoint."), gitButton("Retry",loadDelta));
    }
  };
  if (latest) loadDelta();
  else box.append(gitButton("View changes since this checkpoint", loadDelta));
  return box;
}
