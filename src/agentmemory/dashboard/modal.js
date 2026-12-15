let originalDraft = "";
function draft() {
  return JSON.stringify([form.elements.title.value,form.elements.body.value]);
}
function dirty() {
  if (dialog.open && !form.hidden && draft() !== originalDraft) return true;
  return Boolean(surface.querySelector("[data-changed]"));
}
function ask(title, description, action, callback) {
  const box = $("#confirm");
  if (box.open) return;
  $("#question").textContent = title;
  $("#explain").textContent = description;
  $("#accept").textContent = action;
  $("#keep").onclick = () => box.close();
  $("#accept").onclick = () => { box.close(); callback(); };
  box.showModal();
  $("#keep").focus();
}
function guard(callback) {
  if (dirty()) ask("Discard changes?", "Your unsaved edits will be lost.", "Discard", callback);
  else callback();
}
function closeDialog() {
  if (dialog.hasAttribute('aria-busy')) return;
  if (!form.hidden && draft() !== originalDraft) {
    ask("Discard changes?", "Your unsaved edits will be lost.", "Discard", () => dialog.close());
  } else dialog.close();
}
function watchChanges(container) {
  const snapshot = () => JSON.stringify([...container.querySelectorAll("input, select")]
    .map(node => node.type === "checkbox" ? node.checked : node.value));
  const initial = snapshot();
  container.oninput = () => container.toggleAttribute("data-changed", snapshot() !== initial);
}
window.addEventListener("beforeunload", e => {
  if (dirty()) { e.preventDefault(); e.returnValue = true; }
});
for (const box of [dialog,$("#confirm")]) {
  box.onclick = event => {
    if (event.target !== box) return;
    const rect = box.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right ||
        event.clientY < rect.top || event.clientY > rect.bottom) {
      if (box === dialog) closeDialog();
      else box.close();
    }
  };
}
dialog.oncancel = e => { e.preventDefault(); closeDialog(); };
$("#close").onclick = closeDialog;
dialog.onclose = () => {
  if (dialog.open) return;
  detail.replaceChildren();
  detail.onkeydown = null;
  form.reset();
  if (document.activeElement === document.body) $("h1").focus({preventScroll:true});
};
function openPanel(title, editing = false) {
  revision++;
  $("#dialogTitle").textContent = title;
  $("#message").textContent = "";
  detail.replaceChildren();
  detail.onkeydown = null;
  dialog.className = "";
  form.hidden = !editing;
  if (!dialog.open) dialog.showModal();
  $("#close").focus({preventScroll:true});
  dialog.scrollTop = 0;
}
