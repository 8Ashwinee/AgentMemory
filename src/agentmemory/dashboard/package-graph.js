function packageGraph(node, incoming, outgoing) {
  const make = (tag, attrs) => {
    const el = document.createElementNS("http://www.w3.org/2000/svg",tag);
    for (const [name,value] of Object.entries(attrs)) el.setAttribute(name, value);
    return el;
  };
  const svg = make("svg", {viewBox:"0 0 800 214",role:"img",
    "aria-label":"Direct package relationships. The lists below contain all paths."});
  function label(x,y,text) {
    const el = make("text",{x,y,"text-anchor":"middle",fill:"currentColor"});
    el.textContent = text.length > 22 ? text.slice(0,19) + "…" : text;
    svg.append(el);
  }
  label(400,110,node.title);
  for (const [rows,left] of [[incoming,true],[outgoing,false]]) {
    const col = left ? 115 : 685;
    label(col,22,left ? "Used by" : "Depends on");
    rows.slice(0,5).forEach((e,i)=>{
      const y = 57 + i * 34;
      svg.append(make("line",{x1:left?222:578,y1:y-5,x2:left?298:502,y2:105,stroke:"currentColor"}));
      label(col,y,left ? e.package : e.target);
    });
  }
  return svg;
}
