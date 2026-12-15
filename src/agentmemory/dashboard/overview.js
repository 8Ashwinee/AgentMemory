function jump(name, label, style = "") {
  const button = element("button", label, style);
  button.onclick = () => navigate(name);
  return button;
}

function block(name, label) {
  const box = element("section","","panel");
  const title = element("div","","sectionTitle");
  const link = jump(name,"","link");
  link.append(icon("arrow"));
  link.setAttribute("aria-label","Open " + label);
  title.append(element("h2",label),link);
  box.append(title);
  return box;
}

function recent(name) {
  const sessions = name === "Sessions";
  const box = block(name, sessions ? "Recent sessions" : "Recent decisions");
  box.classList.add("recents");
  for (const item of groups[name].slice(0, sessions ? 4 : 5)) {
    const row = element("button","","recent");
    row.title = item.title;
    row.onclick = () => inspect(item);
    const text = element("span","","ellipsis");
    text.append(element("strong",item.title,"ellipsis"));
    if (sessions) text.append(element("small",item.body,"ellipsis"));
    row.append(icon(name),text);
    if (!sessions && item.files.length) row.append(element("small",item.files[0],"fileName ellipsis"));
    if (!sessions) {
      const status = item.conflict ? "Conflict" : item.reasons.length ? "Review" : "Active";
      row.append(element("span",status,"status " + (status === "Active" ? "healthy" : "warning")));
    } else row.append(icon("right"));
    box.append(row);
  }
  if (!groups[name].length) box.append(element("p",sessions ?
    "Save a checkpoint with your coding agent to see it here." : "Add a decision to start your project memory.","empty"));
  return box;
}

async function overview() {
  const stats = element("div","","stats panel");
  for (const name of ["Decisions","Sessions","Conflicts","Errors"]) {
    const button = jump(name,"");
    const caption = element("span",destinations[name][0]);
    caption.prepend(icon(name));
    button.append(caption,element("strong",groups[name].length));
    stats.append(button);
  }
  const usageBox = block("usage","Token savings");
  usageBox.classList.add("activity");
  const healthBox = block("health","Memory health");
  surface.replaceChildren(stats,usageBox,healthBox,recent("Decisions"),recent("Sessions"));
  if (groups.Sessions.length) surface.prepend(latestHandoff(groups.Sessions[0]));
  if (preferenceValue("started","no") !== "yes") surface.prepend(quickStart());
  async function fill(box,route,draw) {
    const loading = element("p","Loading…","empty");
    box.append(loading);
    try {
      const report = await api(route);
      loading.remove();
      if (box.isConnected) draw(box,report);
    } catch (error) { box.append(element("p",error.message,"empty")); }
    finally { loading.remove(); }
  }
  await Promise.all([fill(usageBox,"usage",activity),fill(healthBox,"health",healthSnapshot)]);
}

function healthSnapshot(box,report) {
  const counts = element("div","","checks");
  const headline = element("div",healthStates[report.status],"result " + report.status);
  headline.prepend(icon("pulse"));
  const segments = element("div","","segments");
  segments.setAttribute("aria-hidden","true");
  for (const [key,label] of [["healthy","Healthy"],["warning","Review"],["critical","Critical"],["unknown","Unknown"],["info","Info"]]) {
    const matches = report.checks.filter(check=>check.severity===key);
    if (!matches.length && ["unknown","info"].includes(key)) continue;
    for (const check of matches) {
      const segment = element("span","",key);
      segment.title = healthLabels[check.code] || check.code;
      segments.append(segment);
    }
    const line = element("div","","checkCount");
    line.append(element("span",label),element("strong",matches.length));
    counts.append(line);
  }
  box.append(headline,segments,counts);
  const flagged = groups.Decisions.filter(item => item.reasons.length).length;
  if (flagged) {
    const review = element("button", flagged + (flagged === 1 ? " decision needs review" : " decisions need review"), "reviewLink");
    review.append(icon("arrow"));
    review.onclick = () => navigate("Decisions", "review");
    box.append(review);
  }
}
