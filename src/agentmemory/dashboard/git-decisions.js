async function evidencePanel(host, mode) {
  const search=analysisInput("Filter by file, ID or keyword");
  const output=element("section");
  const controls=element("div","","actions analysisControls");
  controls.append(search);
  host.append(element("h2",mode==="decisions"?"Decision evidence":"File activity"),controls,output);
  async function refresh() {
    try {
      const data=await api("git/analysis",{mode});
      search.oninput=()=>analysisRows(output,data,null,search.value);
      search.oninput();
      if (mode==="decisions") linkControls(controls,data.items,refresh);
    } catch(error) {output.textContent=error.message;}
  }
  await refresh();
}

function linkControls(controls, rows, refresh) {
  controls.querySelector("details")?.remove();
  const editor=element("details");
  editor.append(element("summary","Manage evidence"));
  const form=element("div","","actions analysisControls");
  const select=element("select");
  select.setAttribute("aria-label","Link type");
  for (const [key,title] of [["commit","Decision and commit"],["error","Decision and error"],["file","Error and file"]])
    select.add(new Option(title,key));
  const record=element("select");
  record.setAttribute("aria-label","Evidence decision");
  for (const row of rows) record.add(new Option("#"+row.decision_id+" "+(row.title || "Review required"),row.decision_id));
  const value=analysisInput("Commit hash");
  const error=analysisInput("Error ID");
  const linked=element("p","","meta");
  function update() {
    const row=rows[record.selectedIndex];
    record.hidden=select.value==="file";
    error.hidden=select.value==="commit";
    value.hidden=select.value==="error";
    value.placeholder=select.value==="file"?"Relative file path":"Commit hash";
    value.setAttribute("aria-label",value.placeholder);
    linked.textContent=record.hidden || !row ? "" : [...row.manual_commits,...row.error_ids.map(i=>"Error #"+i)].join(", ");
  }
  select.onchange=record.onchange=update;
  update();
  async function save(action) {
    const fields={action};
    if (!record.hidden) {
      const row=rows[record.selectedIndex];
      if (!row) return;
      fields.decision_id=row.decision_id;
      fields.revision=row.revision;
    }
    if (!error.hidden) fields.error_id=Number(error.value);
    if (!value.hidden) fields[select.value]=value.value.trim();
    try {
      await api("git/evidence",fields);
      notify("Evidence updated");
      await refresh();
    } catch(e) { linked.textContent=e.message; }
  }
  form.append(select,record,error,value,gitButton("Add or reconfirm",()=>save("add")),gitButton("Remove link",()=>save("remove")));
  editor.append(form,linked);
  controls.append(editor);
}
