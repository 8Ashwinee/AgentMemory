function resumeButton(checkpoint) {
  const button = element("button", "Copy prompt", "copyPrompt");
  button.prepend(icon("copy"));
  button.title = "Copy a prompt to resume this checkpoint in a new agent session";
  button.onclick = async () => {
    const prompt = "Use AgentMemory session_resume with checkpoint_id " + checkpoint.id +
      " and include_changes=true. Summarize the next step and flag any decisions that need review.";
    try {
      await navigator.clipboard.writeText(prompt);
      if (dialog.open) {
        button.replaceChildren(icon("check"), "Copied");
      } else notify("Resume prompt copied");
    } catch {
      openPanel("Copy resume prompt");
      const field = element("textarea");
      field.readOnly = true;
      field.rows = 5;
      field.setAttribute("aria-label", "Resume prompt");
      field.value = prompt;
      detail.append(field);
      field.select();
    }
  };
  return button;
}

function latestHandoff(session) {
  const bar = element("section", "", "handoff");
  const checkpoint = session.checkpoints[0];
  const link = element("button", "", "resume");
  const text = element("span", "", "ellipsis");
  const title = element("span", "", "resumeTitle");
  title.append(element("small", "Latest checkpoint"), element("strong", session.title, "ellipsis"));
  const {remaining, blockers} = checkpoint.notes;
  const hint = blockers.length ? "Blocked by " + blockers[0] :
    remaining.length ? "Next: " + remaining[0] : "No remaining steps";
  text.append(title, element("span", hint, "ellipsis"));
  link.append(icon("branch"), text);
  link.title = session.title + "\n" + hint;
  link.onclick = () => inspect(session);
  bar.append(link, resumeButton(checkpoint));
  return bar;
}
