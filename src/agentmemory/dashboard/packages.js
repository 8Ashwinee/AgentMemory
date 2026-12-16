function showPackages(host, items) {
  const nodes = items.filter(i => i.kind === "package");
  if (!nodes.length) {
    host.append(element("p","No supported package manifests in this scan."));
    return;
  }
  const choose = element("select");
  choose.setAttribute("aria-label","Select package");
  for (const node of nodes) choose.add(new Option(node.title + " · " + node.path,node.path));
  const panel = element("div","","packagePanel");
  host.append(element("h2","Packages"),choose,panel);
  function draw() {
    const node = nodes.find(p=>p.path===choose.value);
    const edges = items.filter(e => e.kind==="package_edge");
    const incoming = edges.filter(e=>e.other===node.path);
    const outgoing = edges.filter(e=>e.path===node.path);
    const unknown = items.filter(e=>e.kind==="unresolved" && e.path===node.path);
    panel.replaceChildren(element("h3",node.title),
      element("p",[node.ecosystem,node.manager,"Workspace " + node.workspace,node.path].join(" · "),"meta"));
    if (incoming.length || outgoing.length) {
      panel.append(packageGraph(node,incoming,outgoing),element("p",
        "Up to five links per side. Inferred links match package names only.","meta"));
    }
    for (const [title,rows] of [["Direct dependencies",outgoing],["Potentially affected dependents",incoming],
                                 ["Unresolved references",unknown]]) {
      panel.append(element("h3", title + " (" + rows.length + ")"));
      for (const edge of rows) {
        if (edge.reason) panel.append(element("p",edge.title + " · " + edge.reason));
        else {
          const target = rows === incoming ? edge.path : edge.other;
          panel.append(gitButton(target + " · " + edge.group + " · " + edge.basis,()=>{
            choose.value = target;
            draw();
            choose.focus();
          }));
        }
      }
    }
  }
  choose.onchange = draw;
  draw();
}
