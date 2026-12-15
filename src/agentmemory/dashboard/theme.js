function preferenceValue(key, fallback) {
  try { return localStorage.getItem("agentmemory." + key) ?? fallback; }
  catch { return fallback; }
}
function remember(key, value) {
  try { localStorage.setItem("agentmemory." + key, value); }
  catch { /* Private browsing can block persistent storage. */ }
}
const root = document.documentElement;
root.dataset.theme = preferenceValue("theme", matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
root.classList.toggle("narrow", preferenceValue("sidebar", "open") === "closed");
