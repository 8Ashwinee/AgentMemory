$("#extra").onclick = () => {
  if (view === "Errors") {
    openPanel("Find similar errors", false);
    const lookup = element("form");
    const label = element("label", "Error message");
    const input = element("textarea");
    input.rows = 4;
    input.required = true;
    input.maxLength = 1024;
    input.value = $("#search").value.slice(0, 1024);
    label.append(input);
    lookup.append(label, element("button", "Find solutions", "primary"));
    detail.append(lookup);
    lookup.onsubmit = event => {
      event.preventDefault();
      if (input.value.trim()) relatedErrors(input.value);
    };
    input.focus();
    return;
  }

  openPanel("Export decisions", false);
  section("Project snapshot", "Download all active decisions, including those outside the current filter. Records needing review are skipped.");
  const actions = element("div", "", "actions");
  for (const [format, title] of [["markdown", "Markdown"], ["jsonl", "JSONL"]]) {
    const button = element("button", title);
    button.onclick = () => download(format, actions);
    actions.append(button);
  }
  detail.append(actions);
};

async function relatedErrors(query, excludeId) {
  $("#suggestions")?.remove();
  const results = element("div", "Finding similar errors…");
  results.id = "suggestions";
  results.setAttribute("aria-live", "polite");
  detail.append(results);
  try {
    const matches = await api("related-errors", {query, exclude_id: excludeId});
    results.replaceChildren(element("h3", matches.length ? "Similar errors" : "No similar errors found"));
    for (const match of matches) {
      const entry = element("details");
      entry.append(element("summary", match.score + "% overlap — " + match.error), element("p", match.solution));
      results.append(entry);
    }
  } catch (error) {
    results.textContent = error.message;
  }
}

async function download(format, actions) {
  const message = $("#message");
  message.textContent = "Preparing download…";
  for (const button of actions.children) button.disabled = true;
  try {
    const data = await api("export/" + format);
    if (!actions.isConnected || !dialog.open) return;
    if (data.count) {
      const link = element("a");
      link.href = URL.createObjectURL(new Blob([data.content], {type: "text/plain;charset=utf-8"}));
      link.download = format === "markdown" ? "decisions.md" : "decisions.jsonl";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    }
    message.textContent = data.count ? data.count + " decisions prepared." : "No eligible decisions.";
    if (data.skipped) message.textContent += " Skipped " + data.skipped + " needing review.";
  } catch (error) {
    if (actions.isConnected) message.textContent = error.message;
  } finally {
    for (const button of actions.children) button.disabled = false;
  }
}
