function empty(heading, note) {
  const box = element("div", "", "empty");
  box.append(icon(view), element("h3", heading), element("p", note));
  records.replaceChildren(box);
}

function renderRecords() {
  if (!groups[view]) return;
  const query = $("#search").value.toLowerCase().trim();
  const errors = view === "Errors";
  $("#extra").hidden = !errors && view !== "Decisions";
  $("#extra").textContent = errors ? "Find similar" : "Export";
  $("#create span").textContent = errors ? "Add error" : "Add decision";
  const priority = $("#sort option[value=priority]");
  priority.disabled = !["Decisions", "Conflicts"].includes(view);
  if (priority.disabled && $("#sort").value === "priority") $("#sort").value = "new";
  const sort = $("#sort").value;
  const terms = preferences.match === "all" ? query.split(/\s+/) : [query];
  const items = groups[view].filter(item => matchesFilter(item) && terms.every(term => item.search.includes(term)));
  if (sort === "old") items.reverse();
  if (sort === "priority") items.sort((a,b) => b.priority - a.priority);
  if (sort === "title") items.sort((a,b) => a.title.localeCompare(b.title));
  page = Math.min(page, Math.max(0, Math.ceil(items.length / pageSize) - 1));
  const start = page * pageSize;
  const end = Math.min(start + pageSize, items.length);
  locationState();
  $("#back").disabled = page === 0;
  $("#next").disabled = end === items.length;
  $("#count").textContent = items.length ? `${start + 1}–${end} of ${items.length}` : "0 records";
  $("#search").placeholder = "Search " + view.toLowerCase();
  if (!items.length) {
    const messages = {
      Decisions: ["No decisions yet", "Use Add decision to save your first project choice."],
      Sessions: ["No sessions yet", "Ask your agent to save a checkpoint with this project."],
      Conflicts: ["No conflicts found", "Decisions with different values for the same key appear here."],
      Archive: ["Archive is empty", "Open a decision to archive it here."],
      Errors: ["No errors saved", "Use Add error to record a problem and the solution that worked."],
    };
    return query || $("#filter").value ? empty("No matches", "Try a different search or clear the field.") : empty(...messages[view]);
  }
  const heading = element("div", "", "row labels");
  const sessions = view === "Sessions";
  heading.append(element("span", errors ? "Error and solution" : sessions ? "Objective" : "Decision"),
    element("span", errors ? "Error ID" : sessions ? "Session ID" : "Evidence", "meta"),
    element("span", sessions ? "Checkpoints" : "Status"));
  heading.append(element("span"));
  records.replaceChildren(heading);
  for (const item of items.slice(start, end)) {
    const row = element("div", "", "record");
    const button = element("button", "", "row");
    const info = element("span");
    info.append(element("strong", item.title, "ellipsis"), element("small", item.body, "ellipsis"));
    const status = errors ? "Solved" : item.archived ? "Archived" : item.conflict ? "Conflict" : item.reasons?.length ? "Review" : "Active";
    const style = status === "Active" ? "active" : status === "Archived" ? "archived" : "review";
    const source = errors ? "#" + item.id : sessions ? item.id.slice(0, 8) : item.files[0] || item.commit?.slice(0, 8) || "—";
    button.append(info, element("span", source, "meta ellipsis"),
      sessions ? element("span", item.checkpoints.length) : element("span", status, "status " + (errors ? "active" : style)));
    button.title = item.title;
    button.onclick = () => inspect(item);
    row.append(button, rowActions(item));
    records.append(row);
  }
}

$("#search").oninput = $("#filter").onchange = $("#sort").onchange = () => { page = 0; renderRecords(); };
$("#back").onclick = () => { page--; renderRecords(); };
$("#next").onclick = () => { page++; renderRecords(); };


let initialFilter = params.get("filter");
function configureFilter() {
  const select = $("#filter");
  const previous = initialFilter ?? select.value;
  initialFilter = null;
  const options = {
    Decisions: {active:"Active", conflict:"Conflict", review:"Needs review", linked:"With evidence"},
    Archive: {linked:"With evidence", edited:"Has revisions"},
    Sessions: {open:"Has next steps", blocked:"Has blockers", linked:"Linked decisions"},
    Errors: {multi:"Multiline errors", short:"Single-line errors"},
    Conflicts: Object.fromEntries(groups.Conflicts.map(item => ["key:" + item.key, item.key]))
  };
  select.replaceChildren(new Option("All records",""));
  for (const [key, label] of Object.entries(options[view])) select.add(new Option(label,key));
  select.value = Object.hasOwn(options[view], previous) ? previous : "";
}

function matchesFilter(item) {
  const value = $("#filter").value;
  switch (value) {
    case "active": return !item.conflict && !item.reasons.length;
    case "conflict": return item.conflict;
    case "review": return item.reasons.length;
    case "linked": return item.checkpoints ? item.checkpoints[0].notes.decision_ids.length : item.commit || item.files.length;
    case "edited": return item.revision > 1;
    case "open": return item.checkpoints[0].notes.remaining.length;
    case "blocked": return item.checkpoints[0].notes.blockers.length;
    case "multi": return item.error.includes("\n");
    case "short": return !item.error.includes("\n");
    default: return !value || value === "key:" + item.key;
  }
}

function rowActions(item) {
  const trigger = element("button","","more");
  trigger.setAttribute("aria-label","Actions for " + item.title);
  trigger.title = "Record actions";
  trigger.append(icon("more"));
  trigger.onclick = () => {
    openPanel(item.title);
    const option = (name, callback) => {
      const button = element("button",name,"related");
      button.onclick = () => callback(button);
      detail.append(button);
    };
    option("View details", () => inspect(item));
    if (item.checkpoints) {
      option("Copy session ID", async () => {
        try { await navigator.clipboard.writeText(item.id); dialog.close(); notify("Session ID copied"); }
        catch { $("#message").textContent = "Clipboard unavailable. Copy from the session details."; }
      });
    } else if (item.solution) errorActions(item);
    else {
      if (!item.archived) option("Edit decision", () => showForm(item));
      option(item.archived ? "Restore decision" : "Archive decision",
        button => save(item.archived ? "restore" : "archive", {id:item.id},button));
    }
  };
  return trigger;
}
