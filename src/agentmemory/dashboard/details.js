function reviewArchive(items) {
  openPanel("Archive suggestions", false);
  section(items.length ? "Review before archiving" : "No decisions to review",
    "Minimum days since the last save, edit or restore — " + preferences.archive_days +
    ". We skip decisions with unknown dates, keys, Git evidence or checkpoint links.");
  for (const item of items.sort((a, b) => b.archiveAge - a.archiveAge)) {
    const link = element("button", item.archiveAge + " days — " + item.title, "related");
    link.onclick = () => inspect(item);
    detail.append(link);
  }
}

function section(title, value) {
  if (value?.length) detail.append(element("h3", title), element("p", value));
}

async function inspect(item) {
  openPanel(item.title, false);
  const current = revision;
  if (item.solution) {
    section("Solution", item.solution);
    errorActions(item);
    relatedErrors(item.error, item.id);
    return;
  }
  if (item.checkpoints) {
    section("Session ID", item.id);
    for (const [index, checkpoint] of item.checkpoints.entries()) {
      const notes = checkpoint.notes;
      section("Checkpoint " + (item.checkpoints.length - index), notes.objective);
      section("Checkpoint ID", checkpoint.id);
      detail.append(resumeButton(checkpoint), checkpointChanges(checkpoint, index === 0));
      section("Completed", notes.completed.join("\n"));
      section("Next steps", notes.remaining.join("\n"));
      section("Blockers", notes.blockers.join("\n"));
      section("Decision IDs", notes.decision_ids.join(", "));
      section("Git commit", checkpoint.commit);
    }
    return;
  }
  if (item.conflict) section("Conflict", "Another active decision has a different value for this key.");
  section("Needs review", item.reasons.join("\n"));
  section("Decision #" + item.id + " / Revision " + item.revision, item.body);
  if (item.archiveAge) section("Archive suggestion", item.archiveAge + " days since the last save, edit or restore. Reads do not reset this age.");
  if (item.priority) section("Handoff priority", item.priority + " points from recent checkpoints");
  if (item.key) section(item.key, item.value);
  section("Git commit", item.commit);
  section("Source files", item.files.join("\n"));
  const action = item.archived ? "restore" : "archive";
  const button = element("button", item.archived ? "Restore decision" : "Archive decision");
  button.onclick = () => save(action, {id:item.id}, button);
  const actions = element("div", "", "actions");
  if (!item.archived) {
    const edit = element("button", "Edit decision", "primary");
    edit.onclick = () => showForm(item);
    actions.append(edit);
  }
  actions.append(button);
  detail.append(actions);
  if (item.conflict) compareChoices(item);
  if (!item.archived) showSimilar(item, current);
  try {
    const versions = await api("history/" + item.id);
    if (revision !== current) return;
    for (const version of versions.reverse()) section("Revision " + version.revision_number, version.title + "\n" + version.body);
  } catch (error) {
    if (revision === current) section("History unavailable", error.message);
  }
}

async function save(action, fields, button) {
  const current = revision;
  button.disabled = true;
  dialog.setAttribute("aria-busy","true");
  try {
    await api(action, fields);
    if (current !== revision) return;
    dialog.close();
    notify("Memory updated");
    if (action === "update" || action === "error-update") {
      await load();
      const items = action === "update" ? groups.Decisions : groups.Errors;
      const saved = items?.find(item => item.id === fields.id);
      if (saved && current === revision) inspect(saved);
      return;
    }
    if (action === "error") view = "Errors";
    $("#filter").value = "";
    if (action === "add" || action === "restore") view = "Decisions";
    $("#search").value = "";
    $("#sort").value = action === "resolve" ? "priority" : preferences.sort;
    page = 0;
    await load();
  } catch (error) {
    if (current === revision) $("#message").textContent = error.message;
  } finally {
    dialog.removeAttribute("aria-busy");
    button.disabled = false;
  }
}

function showForm(item, error = false) {
  const kind = error ? "error" : "decision";
  openPanel((item ? "Edit " : "Add ") + kind, true);
  const title = element(error ? "textarea" : "input");
  title.name = "title";
  title.required = true;
  if (error) title.rows = 3;
  form.elements.namedItem("title").replaceWith(title);
  const body = form.elements.namedItem("body");
  const submit = form.querySelector("button[type=submit]");
  $("#titleLabel").textContent = error ? "Error message" : "Title";
  $("#bodyLabel").textContent = error ? "Solution" : "Decision";
  title.maxLength = error ? 1024 : 256;
  body.maxLength = error ? 4096 : 16384;
  title.value = item?.title ?? "";
  body.value = item?.body ?? "";
  const originalTitle = title.value;
  const originalBody = body.value;
  submit.textContent = item ? "Save changes" : "Save " + kind;
  if (item && !error) section("Revision " + item.revision, "Saving keeps the previous version in history.");
  $("#cancel").onclick = () => guard(() => item ? inspect(item) : dialog.close());
  form.onsubmit = event => {
    event.preventDefault();
    if (submit.disabled) return;
    if (error) {
      const pair = {error: title.value, solution: body.value};
      if (!item) return save("error", pair, submit);
      if (title.value === originalTitle) pair.error = item.error;
      if (body.value === originalBody) pair.solution = item.solution;
      return save("error-update", {...originalError(item), ...pair}, submit);
    }
    const fields = {title: title.value, body: body.value};
    if (item) {
      if (title.value === originalTitle && body.value === originalBody) return inspect(item);
      if (title.value === originalTitle) fields.title = item.title;
      if (body.value === originalBody) fields.body = item.body;
      fields.id = item.id;
      fields.revision = item.revision;
    }
    save(item ? "update" : "add", fields, submit);
  };
  originalDraft = draft();
  title.focus();
}

function compareChoices(item) {
  const choices = groups.Conflicts.filter(other => other.key === item.key);
  const versions = Object.fromEntries(choices.map(other => [other.id, other.revision]));
  const alternatives = choices.filter(other => other.value !== item.value);
  section("Resolve " + item.key, "Keep all decisions with the selected value. Archive these alternatives:");
  for (const other of alternatives) {
    const link = element("button", "#" + other.id + " / " + other.value + " — " + other.title, "related");
    link.onclick = () => inspect(other);
    detail.append(link);
  }
  const resolve = element("button", "Keep " + item.value + " and archive " + alternatives.length, "primary related");
  resolve.onclick = () => {
    ask("Resolve conflict?", "You can restore the archived alternatives from Archive.", "Resolve", () => {
      save("resolve", {id:item.id, key:item.key, versions}, resolve);
    });
  };
  detail.append(resolve);
}

async function showSimilar(item, current) {
  const container = element("div");
  detail.append(container);
  try {
    const suggestions = await api("similar/" + item.id);
    if (current !== revision || !suggestions.length) return;
    container.append(element("h3", "Similar decisions"));
    for (const suggestion of suggestions) {
      const other = groups.Decisions.find(record => record.id === suggestion.id);
      if (!other) continue;
      const link = element("button", suggestion.score + "% overlap — " + suggestion.title, "related");
      link.onclick = () => inspect(other);
      container.append(link);
    }
  } catch (error) {
    if (current === revision) container.append(element("p", error.message));
  }
}
