// Local line icons, distributed under the project MIT license.
const paths = {
  branch:"M6 8v8M6 16c0-6 12-1 12-8M9 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0M9 19a3 3 0 1 1-6 0 3 3 0 1 1 6 0M21 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  agents:"M5 7h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2ZM12 7V3H9M8 12v2m8-2v2M1 12v3m22-3v3",
  guide:"M12 6C9 4 6 4 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14",
  copy:"M9 9h12v12H9zM15 6V3H3v12h3",
  Overview:"M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  panel:"M3 3h18v18H3zM10 3v18",
  switch:"m8 9 4-4 4 4m-8 6 4 4 4-4",
  settings:"M4 7h5m4 0h7M4 17h9m4 0h3M9 4h4v6H9zM13 14h4v6h-4z",
  storage:"M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0",
  more:"M5 12h.5m6 0h.5m6 0h.5",
  check:"m5 12 5 5L20 6",
  token:"M12 2 3 7v10l9 5 9-5V7zM3 7l9 5 9-5m-9 5V12",
  arrow:"M5 12h14m-5-5 5 5-5 5",
  branch:"M6 3v12m0 6a3 3 0 1 0 0-6 3 3 0 1 0 0 6M18 3a3 3 0 1 0 0 6 3 3 0 1 0 0-6M18 9q0 7-9 8",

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
  svg.setAttribute("class", "icon-" + name);
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", paths[name]);
  svg.append(path);
  return svg;
}

function element(tag, text = "", style = "") {
  const node = document.createElement(tag);
  if (tag === "button") node.type = "button";
  node.className = style;
  node.textContent = text;
  return node;
}

const $ = selector => document.querySelector(selector);
document.querySelectorAll("[data-icon]").forEach(node => node.replaceWith(icon(node.dataset.icon)));
