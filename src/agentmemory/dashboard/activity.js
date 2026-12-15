// Use the same byte-to-token estimate as the full usage report.
function activity(box, report) {
  const period = element("select");
  period.setAttribute("aria-label", "Token savings period");
  for (const count of [7, 14, 30]) period.add(new Option("Last " + count + " days", count));
  period.value = "14";
  const body = element("div", "", "trend");
  box.append(body);
  if (report.git) box.querySelector(".sectionTitle button").before(period);
  period.onchange = draw;
  draw();

  function draw() {
    const length = Number(period.value);
    const days = Array.from({length}, (_, index) => {
      const date = new Date(report.today + "T00:00:00Z");
      date.setUTCDate(date.getUTCDate() - length + 1 + index);
      const iso = date.toISOString().slice(0, 10);
      const label = date.toLocaleDateString("en-US", {month:"short", day:"numeric", timeZone:"UTC"});
      return {label, ...usageTotals(report.rows.filter(row => row.day === iso))};
    });
    const calls = days.reduce((sum, d) => sum + d.calls, 0);
    if (!report.git || !calls) {
      body.replaceChildren(element("p", report.git ?
        "No MCP calls in this period. Ask your agent to search project memory." :
        "Usage is available in a Git worktree. Start the dashboard without --project.", "empty"));
      return;
    }
    const format = n => n.toLocaleString("en-US");
    const headline = element("div", "", "result");
    const total = days.reduce((sum, d) => sum + d.saved, 0);
    headline.append(element("strong", format(estimatedTokens(total))), element("span","estimated tokens saved"),
      element("small", format(calls) + (calls === 1 ? " MCP call" : " MCP calls")));
    const graph = element("div","","trendPlot");
    const peak = Math.max(1,...days.map(d => estimatedTokens(d.saved)));
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox","0 0 1000 100");
    svg.setAttribute("preserveAspectRatio","none");
    svg.setAttribute("aria-hidden","true");
    const coords = days.map((d,i) => [1000*i/(length-1), 95-89*estimatedTokens(d.saved)/peak]);
    for (const [kind, end] of [["area"," L1000 100 H0 Z"],["curve",""]]) {
      const path = document.createElementNS(svg.namespaceURI,"path");
      path.setAttribute("class", kind);
      path.setAttribute("d", "M" + coords.join(" L") + end);
      path.setAttribute("vector-effect", "non-scaling-stroke");
      svg.append(path);
    }
    graph.append(svg);
    const points = element("div", "", "points");
    const step = Math.ceil((length-1)/4);
    days.forEach((day,i) => {
      const point = element("span","","point");
      const label = day.label + " UTC • " + format(estimatedTokens(day.saved)) + " saved • " + day.calls + " calls";
      point.setAttribute("role", "img");
      point.setAttribute("aria-label",label);
      point.tabIndex = i === length-1 ? 0 : -1;
      point.append(element("span",label,"tip"));
      if (i===length-1 || (i%step===0 && length-i>step/2+1)) point.append(element("small",day.label));
      point.onkeydown = e => {
        const move = {ArrowLeft:-1,ArrowRight:1}[e.key];
        if (!move) return;
        e.preventDefault();
        const next = points.children[i+move];
        if (next) { point.tabIndex = -1; next.tabIndex = 0; next.focus(); }
      };
      points.append(point);
    });
    graph.append(points);
    body.replaceChildren(headline, graph);
  }
}
