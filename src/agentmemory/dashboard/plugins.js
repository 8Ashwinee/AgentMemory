async function addExportPlugins(actions) {
  try {
    const plugins = await api("plugins");
    for (const spec of plugins.filter(item => item.type === "export" && item.enabled)) {
      const button = element("button", spec.name);
      button.onclick = () => download("text", actions, spec.name);
      actions.append(button);
    }
  } catch {
    if (actions.isConnected) $("#message").textContent = "Local templates unavailable.";
  }
}

function pluginCard(spec) {
  const card = element("details", "", "checkRow");
  const summary = element("summary");
  const state = spec.enabled ? "Enabled" : "Disabled";
  summary.append(element("span", spec.name), element("span", state, "status " + (spec.enabled ? "healthy" : "info")));
  card.append(summary, element("p", spec.description));
  if (spec.type !== "invalid") {
    const content = spec.rule ? JSON.stringify(spec.rule, null, 2) : spec.template;
    card.append(element("pre", content, "pluginText"));
  }
  const actions = element("div", "", "actions");
  if (spec.type !== "invalid") {
    const toggle = element("button", spec.enabled ? "Disable" : "Enable");
    toggle.onclick = () => managePlugins({action: spec.enabled ? "disable" : "enable", name: spec.name});
    actions.append(toggle);
  }
  if (spec.enabled && spec.type === "export") {
    const button = element("button", "Export decisions");
    button.onclick = () => download("text", actions, spec.name);
    actions.append(button);
  }
  if (spec.enabled && spec.type === "health-rule") {
    const check = element("button", "Run health check");
    check.onclick = () => $("#health").click();
    actions.append(check);
  }
  const remove = element("button", "Remove");
  remove.onclick = () => {
    const cancel = element("button", "Cancel");
    const confirm = element("button", "Confirm removal", "review");
    const original = Array.from(actions.children);
    cancel.onclick = () => actions.replaceChildren(...original);
    confirm.onclick = () => managePlugins({action: "remove", name: spec.name, confirm: true});
    actions.replaceChildren(cancel, confirm);
    cancel.focus();
  };
  actions.append(remove);
  card.append(actions);
  return card;
}

async function managePlugins(fields) {
  const current = revision;
  const controls = detail.querySelectorAll("button, input");
  for (const button of controls) button.disabled = true;
  $("#message").textContent = "";
  try {
    const specs = await api("plugins", fields);
    if (current !== revision) return;
    const file = element("input");
    file.type = "file";
    file.accept = ".toml";
    file.hidden = true;
    file.onchange = async () => {
      const selected = file.files[0];
      file.value = "";
      if (!selected) return;
      if (!selected.name.toLowerCase().endsWith(".toml") || selected.size > 16384) {
        $("#message").textContent = "Select a TOML file up to 16 KiB.";
        return;
      }
      try {
        const toml = new TextDecoder("utf-8", {fatal:true}).decode(await selected.arrayBuffer());
        if (current === revision) await managePlugins({action: "install", toml});
      } catch {
        if (current === revision) $("#message").textContent = "Cannot read this UTF-8 file.";
      }
    };
    const add = element("button", "Import TOML", "primary");
    add.onclick = () => file.click();
    detail.replaceChildren(element("p", "Local templates and health rules for this project. Review each import before enabling it."), add, file);
    for (const [kind, title] of [["health-rule","Health rules"], ["export","Export templates"], ["invalid","Invalid plugins"]]) {
      const group = specs.filter(item => item.type === kind);
      if (!group.length && kind === "invalid") continue;
      detail.append(element("h3", title));
      if (!group.length) detail.append(element("p", "None installed.", "meta"));
      for (const spec of group) detail.append(pluginCard(spec));
    }
  } catch (error) {
    if (current === revision) $("#message").textContent = fields?.action === "install" ?
      "Import failed. Use plugin validate to check the file and check for a duplicate name." : error.message;
  } finally {
    for (const button of controls) button.disabled = false;
  }
}

$("#plugins").onclick = () => {
  openPanel("Project plugins", false);
  managePlugins();
};
