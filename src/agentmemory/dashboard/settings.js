function settingsGroup(parent, title) {
  const group = element("section", "", "settingsGroup");
  if (title) group.append(element("h3", title));
  parent.append(group);
  return group;
}

function preference(group, label, name, value, choices) {
  const row = element("label", label);
  const control = element(choices ? "select" : "input");
  control.name = name;
  if (choices) {
    for (const [key, text] of Object.entries(choices)) control.add(new Option(text, key));
    control.value = value;
  } else if (typeof value === "boolean") {
    control.type = "checkbox";
    control.checked = value;
  } else {
    Object.assign(control, {type: "number", min: 1, max: 36500, required: true, value});
  }
  row.append(control);
  group.append(row);
  return control;
}

function settingsSchedule(target, schedule) {
  target.replaceChildren();
  scheduleControls(schedule, target, async (route, fields) => {
    const buttons = target.querySelectorAll("button, select");
    for (const control of buttons) control.disabled = true;
    const message = element("p");
    message.setAttribute("role", "status");
    target.append(message);
    try {
      const data = await api(route, fields);
      settingsSchedule(target, data.schedule);
      message.textContent = "Schedule saved.";
      target.append(message);
    } catch (error) {
      message.textContent = error.message;
      for (const control of buttons) control.disabled = false;
    }
  });
}

function renderSettings(settings, schedule) {
  const editor = element("form");
  detail.replaceChildren(editor);
  const archive = settingsGroup(editor, "Archiving");
  const days = preference(archive, "Suggest after (days)", "archive_days", settings.archive_days);
  const auto = preference(archive, "Archive eligible decisions on startup", "auto_archive", settings.auto_archive);
  archive.append(element("p", "Applies on the next dashboard launch. You can restore decisions from Archive.", "meta"));

  const search = settingsGroup(editor, "Dashboard search");
  const match = preference(search, "Match", "match", settings.match, {phrase: "Exact phrase", all: "All terms"});
  const sort = preference(search, "Default order", "sort", settings.sort, {
    priority: "Priority", new: "Newest first", old: "Oldest first", title: "Title A to Z",
  });

  const privacy = settingsGroup(editor, "Privacy");
  const query = preference(privacy, "Include searches in the browser address", "include_query", settings.include_query);
  const usage = preference(privacy, "Record local MCP usage counts", "usage", settings.usage);
  privacy.append(element("p", "Counters track calls and response sizes for Git projects. Turning them off keeps existing reports. AGENTMEMORY_USAGE=0 always disables recording.", "meta"));

  const saveButton = element("button", "Save preferences", "primary");
  const feedback = element("p");
  feedback.setAttribute("role", "status");
  editor.append(saveButton, feedback);
  editor.onsubmit = async event => {
    event.preventDefault();
    if (saveButton.disabled) return;
    const fields = {
      revision: settings.revision, archive_days: days.valueAsNumber, auto_archive: auto.checked,
      match: match.value, sort: sort.value, include_query: query.checked, usage: usage.checked,
    };
    for (const control of editor.elements) control.disabled = true;
    feedback.textContent = "Saving…";
    try {
      settings = await api("settings", fields);
      preferences = settings;
      $("#sort").value = settings.sort;
      page = 0;
      render();
      await load();
      feedback.textContent = "Preferences saved.";
    } catch (error) {
      feedback.textContent = error.message;
    } finally {
      for (const control of editor.elements) control.disabled = false;
    }
  };
  settingsSchedule(settingsGroup(detail), schedule);
}

$("#settings").onclick = async () => {
  openPanel("Project settings", false);
  const current = revision;
  detail.append(element("p", "Loading settings…"));
  try {
    const data = await api("settings");
    if (revision === current) renderSettings(data.settings, data.schedule);
  } catch (error) {
    if (revision === current) detail.replaceChildren(element("p", error.message));
  }
};
