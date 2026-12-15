const destinations = {
  Overview: ["Overview","Overview"], Decisions: ["Decisions","Decisions"], Sessions: ["Sessions","Sessions"],
  Conflicts: ["Conflicts","Conflicts"], Errors: ["Error Memory","Errors"], Archive: ["Archive","Archive"],
  discovery: ["Git Intelligence","branch"],
  health: ["Memory Health","pulse"], usage: ["Usage & Token Savings","chart"], plugins: ["Plugins","plugin"],
  agents: ["Agents","agents"], storage: ["Storage & Backups","storage"], settings: ["Settings","settings"]
};
const pages = {Overview: overview, agents: showAgents, health: showHealth, plugins: managePlugins, usage: showUsage,
  discovery: showDiscovery, settings: showSettings, storage: () => storageAction("storage")};
if (!Object.hasOwn(destinations, view)) view = "Overview";

function locationState() {
  const state = new URLSearchParams({view});
  if (views.includes(view)) {
    state.set("sort", $("#sort").value);
    state.set("page", page);
    if (!$("#filter").value.startsWith("key:") || preferences.include_query) state.set("filter", $("#filter").value);
    if (preferences.include_query) state.set("q", $("#search").value);
  }
  history.replaceState(null, "", "#" + token + "?" + state);
}

function render() {
  if (!preferences || !groups.Decisions) return;
  generation++;
  const title = destinations[view][0];
  document.title = title + " | AgentMemory";
  $("#current").textContent = $("h1").textContent = title;
  for (const button of $("nav").querySelectorAll("button")) {
    if (button.dataset.view === view) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  for (const key of ["Decisions","Sessions","Conflicts","Errors","Archive"]) {
    const count = groups[key].length;
    const badge = $("#" + key + " .navCount");
    badge.textContent = count.toLocaleString("en-US");
    badge.hidden = !count;
  }
  $("#notice").textContent = "";
  $("#create span").textContent = view === "Errors" ? "Add error" : "Add decision";
  $("#create").hidden = !["Overview","Decisions","Errors"].includes(view);
  $("#extra").hidden = !["Errors","Decisions"].includes(view);
  $("#archiveReview").hidden = view !== "Archive";
  $("#listing").hidden = !views.includes(view);
  surface.hidden = !$("#listing").hidden;
  surface.className = "page " + view;
  surface.replaceChildren();
  if (surface.hidden) {
    configureFilter();
    renderRecords();
  } else {
    locationState();
    surface.textContent = "Loading…";
    pages[view]();
  }
}

function navigate(name, filter = "") {
  if (loading || !groups.Decisions) return;
  const go = () => {
    closeMenu();
    if (dialog.open) dialog.close();
    view = name;
    $("#sort").value = preferences.sort;
    $("#search").value = "";
    initialFilter = filter;
    $("#filter").value = "";
    page = 0;
    render();
    window.scrollTo(0,0);
    if (!dialog.open) $("h1").focus({preventScroll:true});
  };
  guard(go);
}

for (const [name,[title,symbol]] of Object.entries(destinations)) {
  const button = element("button");
  button.dataset.view = name;
  button.id = name;
  button.dataset.tip = title;
  button.setAttribute("aria-label",title);
  button.append(icon(symbol),element("span",title));
  if (views.includes(name)) button.append(element("span","","navCount"));
  button.onclick = () => navigate(name);
  if (name === "Overview" || name === "health") $("nav").append(element("div",name === "Overview" ? "Project" : "Manage","navLabel"));
  $("nav").append(button);
}

const compact = matchMedia("(max-width: 960px)");
function closeMenu() {
  root.classList.remove("menuOpen");
  $("main").inert = false;
  $("#sidebar").inert = compact.matches;
  $("#expand").setAttribute("aria-expanded","false");
}
compact.onchange = closeMenu;
closeMenu();
$("#expand").onclick = () => {
  if (compact.matches) {
    root.classList.add("menuOpen");
    $("#sidebar").inert = false;
    $("main").inert = true;
    $("#expand").setAttribute("aria-expanded","true");
    $("#collapse").focus();
  } else {
    root.classList.remove("narrow");
    remember("sidebar","open");
    $("#collapse").focus();
  }
};
$("#collapse").onclick = () => {
  if (compact.matches) closeMenu();
  else {
    root.classList.add("narrow");
    remember("sidebar","closed");
  }
  $("#expand").focus();
};
document.addEventListener("pointerdown", event => {
  if (root.classList.contains("menuOpen") && !event.target.closest("aside,dialog")) closeMenu();
});
function themeLabel() {
  const dark = root.dataset.theme === "dark";
  $("#theme").replaceChildren(icon(dark ? "sun" : "moon"),element("span",dark ? "Light theme" : "Dark theme"));
  $("#theme").title = dark ? "Use light theme" : "Use dark theme";
}
themeLabel();
$("#theme").onclick = () => {
  root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
  remember("theme",root.dataset.theme);
  themeLabel();
};
$("#refresh").onclick = () => guard(load);
$("#create").onclick = () => showForm(null,view === "Errors");
$("#projectPicker").onclick = selectProject;
$("#global").onclick = $("#quick").onclick = palette;
if (/Mac/.test(navigator.platform)) $("kbd").textContent = "⌘ K";
document.addEventListener("keydown", event => {
  if (document.querySelector("dialog[open]")) return;
  if (event.key === "Escape" && root.classList.contains("menuOpen")) $("#collapse").click();
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    palette();
  }
});
load();
