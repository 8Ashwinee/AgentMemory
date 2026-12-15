const paths = {
  pulse: "M2 12h5l3-9 4 18 3-9h5",
  plugin: "M8 3v5m8-5v5M5 8h14v3a7 7 0 0 1-14 0zM12 18v4",
  chart: "M4 4v16h17M9 15v-4M14 15V5M19 15V9",
  Errors: "M8 5h8v3H8zM6 12h12v4a6 6 0 0 1-12 0zM3 9l3 3m15-3-3 3M3 16h3m12 0h3M4 22l3-3m13 3-3-3M12 12v9",
  layers: "M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5",
  folder: "M2 6q0-2 2-2h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2z",
  refresh: "M20 10a8 8 0 1 0-1 7 M20 4v6h-6",
  moon: "M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11Z",
  sun: "M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1",
  plus: "M12 5v14M5 12h14",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0M15 15l6 6",
  left: "M15 6l-6 6 6 6", right: "M9 6l6 6-6 6", close: "M6 6l12 12M6 18L18 6",
  lock: "M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3",
  Decisions: "M6 3h9l5 5v13H5V3zM14 3v6h6M9 13h7M9 17h5",
  Sessions: "M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v5l3 2",
  Conflicts: "M12 3L2 21h20zM12 10v4m0 3v.2",
  Archive: "M3 4h18v5H3zM5 9v11h14V9M10 13h4",
};

function icon(name) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", paths[name]);
  svg.append(path);
  return svg;
}

function element(tag, text = "", style = "") {
  const node = document.createElement(tag);
  node.className = style;
  node.textContent = text;
  return node;
}

const $ = selector => document.querySelector(selector);
document.querySelectorAll("[data-icon]").forEach(node => node.replaceWith(icon(node.dataset.icon)));
const dialog = $("dialog");
const detail = $("#detail");
const records = $("#records");
const form = $("form");
const views = ["Decisions", "Sessions", "Conflicts", "Errors", "Archive"];
const pageSize = 10;
const [token, filters] = location.hash.slice(1).split("?");
const params = new URLSearchParams(filters);
let view = views.includes(params.get("view")) ? params.get("view") : views[0];
let page = Math.max(0, parseInt(params.get("page")) || 0);
let groups = {};
let preferences;
let revision = 0;
$("#search").value = params.get("q") || "";
$("#sort").value = ["new", "old", "title", "priority"].includes(params.get("sort")) ? params.get("sort") : "priority";

async function api(route, fields) {
  const options = {headers: {"X-AgentMemory": token}};
  if (fields) {
    options.method = "POST";
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(fields);
  }
  const response = await fetch("/api/" + route, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data);
  return data;
}

function empty(heading, note) {
  const box = element("div", "", "empty");
  box.append(icon(view), element("h3", heading), element("p", note));
  records.replaceChildren(box);
}

function render() {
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
  const items = groups[view].filter(item => terms.every(term => item.search.includes(term)));
  if (sort === "old") items.reverse();
  if (sort === "priority") items.sort((a,b) => b.priority - a.priority);
  if (sort === "title") items.sort((a,b) => a.title.localeCompare(b.title));
  page = Math.min(page, Math.max(0, Math.ceil(items.length / pageSize) - 1));
  const start = page * pageSize;
  const end = Math.min(start + pageSize, items.length);
  const state = new URLSearchParams({view, sort, page});
  if (preferences.include_query) state.set("q", $("#search").value);
  history.replaceState(null, "", "#" + token + "?" + state);
  $("#back").disabled = page === 0;
  $("#next").disabled = end === items.length;
  $("#count").textContent = items.length ? `${start + 1}–${end} of ${items.length}` : "0 records";
  $("#search").placeholder = "Search " + view.toLowerCase();
  for (const button of $("nav").children) {
    if (button.textContent === view) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  if (!items.length) {
    const messages = {
      Decisions: ["No decisions yet", "Use Add decision to save your first project choice."],
      Sessions: ["No sessions yet", "Ask your agent to save a checkpoint with this project."],
      Conflicts: ["No conflicts found", "Decisions with different values for the same key appear here."],
      Archive: ["Archive is empty", "Open a decision to archive it here."],
      Errors: ["No errors saved", "Use Add error to record a problem and the solution that worked."],
    };
    return query ? empty("No matches", "Try a different search or clear the field.") : empty(...messages[view]);
  }
  const heading = element("div", "", "row labels");
  const sessions = view === "Sessions";
  heading.append(element("span", errors ? "Error and solution" : sessions ? "Objective" : "Decision"),
    element("span", errors ? "Error ID" : sessions ? "Session ID" : "Evidence", "meta"),
    element("span", sessions ? "Checkpoints" : "Status"));
  records.replaceChildren(heading);
  for (const item of items.slice(start, end)) {
    const button = element("button", "", "row");
    const info = element("span");
    info.append(element("strong", item.title, "ellipsis"), element("small", item.body, "ellipsis"));
    const status = errors ? "Solved" : item.archived ? "Archived" : item.conflict ? "Conflict" : item.reasons?.length ? "Review" : "Active";
    const style = status === "Active" ? "active" : status === "Archived" ? "archived" : "review";
    const source = errors ? "#" + item.id : sessions ? item.id.slice(0, 8) : item.files[0] || item.commit?.slice(0, 8) || "—";
    button.append(info, element("span", source, "meta ellipsis"),
      sessions ? element("span", item.checkpoints.length) : element("span", status, "status " + (errors ? "active" : style)), icon("right"));
    button.onclick = () => inspect(item);
    records.append(button);
  }
}

async function load() {
  $("#archiveReview").disabled = true;
  $("#refresh").disabled = true;
  $("#create").disabled = true;
  $("#back").disabled = $("#next").disabled = true;
  $("#count").textContent = "";
  $("#extra").hidden = true;
  $("#stats").replaceChildren();
  records.replaceChildren(element("div", "Loading local memory…", "empty"));
  groups = {};
  try {
    const data = await api("memory");
    if (!preferences && !params.has("sort")) $("#sort").value = data.settings.sort;
    preferences = data.settings;
    $("#project").textContent = data.project;
    const decisions = data.decisions.map(item => ({
      ...item, search: [item.title,item.body,item.key,item.value,item.commit,...item.files].join(" ").toLowerCase()
    }));
    groups.Decisions = decisions.filter(item => !item.archived);
    const suggestions = groups.Decisions.filter(item => item.archiveAge);
    $("#archiveReview").textContent = "Archive suggestions (" + suggestions.length + ")";
    $("#archiveReview").onclick = () => reviewArchive(suggestions);
    $("#archiveReview").disabled = false;
    groups.Archive = decisions.filter(item => item.archived);
    groups.Conflicts = decisions.filter(item => item.conflict);
    groups.Errors = data.errors.map(item => ({
      ...item, title: item.error, body: item.solution, search: (item.error + " " + item.solution).toLowerCase()
    }));
    groups.Sessions = data.sessions.map(session => {
      const notes = session.checkpoints[0].notes;
      return {...session, title: notes.objective, body: notes.remaining.join(", ") || "No remaining steps",
        search: JSON.stringify(session).toLowerCase()};
    });
    for (const name of views) {
      const stat = element("div", "", "stat");
      const label = element("span", name === "Archive" ? "Archived" : name);
      label.append(element("strong", groups[name].length));
      stat.append(icon(name), label);
      $("#stats").append(stat);
    }
    render();
    $("#create").disabled = false;
  } catch (error) {
    groups = {};
    empty("Memory unavailable", error.message + " Retry with Refresh.");
  } finally {
    $("#refresh").disabled = false;
  }
}

for (const name of views) {
  const tab = element("button", name);
  tab.prepend(icon(name));
  tab.onclick = () => {
    view = name;
    if (preferences) $("#sort").value = preferences.sort;
    page = 0;
    $("#search").value = "";
    render();
  };
  $("nav").append(tab);
}
$("#search").oninput = $("#sort").onchange = () => { page = 0; render(); };
$("#back").onclick = () => { page--; render(); };
$("#next").onclick = () => { page++; render(); };
$("#refresh").onclick = load;
$("#close").onclick = () => dialog.close();
$("#create").onclick = () => showForm(null, view === "Errors");

function setTheme(dark) {
  document.documentElement.classList.toggle("dark", dark);
  $("#theme").replaceChildren(icon(dark ? "sun" : "moon"));
}
setTheme(matchMedia("(prefers-color-scheme: dark)").matches);
$("#theme").onclick = () => setTheme(!document.documentElement.classList.contains("dark"));
load();
