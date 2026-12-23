/* The Local map. Pick a layer (counties or school districts), pick a system on the map or by name, and read its overview.
   Geometry comes from the measure pages' shared files (geo-county.js, geo-system.js), loaded once per layer.
   Figures come from local-map.js (window.LOCAL_MAP). */
(function () {
  var D = window.LOCAL_MAP, box = document.getElementById("lmapbox");
  if (!D || !box) return;
  var root = box.getAttribute("data-root");
  var svg = document.getElementById("lmap"), panel = document.getElementById("lpanel");
  var search = document.getElementById("lsearch"), list = document.getElementById("lnames");
  var legend = document.getElementById("llegend");
  var NS = "http://www.w3.org/2000/svg", geo = {}, layer = null, sel = null;
  var RAMP = ["#d1d9a4", "#8fc090", "#4aa391", "#188087", "#0f5a77", "#1c3457"];   // teal ramp, descriptive measures
  var CUTS = { county: [15, 20, 25, 30, 35], system: [10, 20, 30, 40, 50] };
  var LABEL = { county: "Counties", system: "School districts" };
  var GEOFILE = { county: box.getAttribute("data-geo-county"), system: box.getAttribute("data-geo-system") };

  function m(v) { if (v == null) return "n/a"; var a = Math.abs(v) / 1e6; return (v < 0 ? "−" : "") + "$" + a.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + "M"; }
  function big(v) { if (v == null) return "n/a"; return Math.abs(v) >= 1e9 ? "$" + (v / 1e9).toFixed(2) + " billion" : m(v); }
  function pct(v) { return v == null ? "n/a" : v.toFixed(1) + "%"; }
  function chg(a, b) { if (!a || b == null) return ""; var c = 100 * (b / a - 1); return (c >= 0.05 ? "+" : c <= -0.05 ? "−" : "") + Math.abs(c).toFixed(1) + "%"; }
  function ty(y) { return typeof y === "number" ? y : parseInt(y.slice(0, 4), 10); }   // school year 2024-25 = tax year 2024
  function real(a, ya, b, yb) {                       // change after inflation, Midwest CPI-U
    var da = D.defl[ty(ya)], db = D.defl[ty(yb)];
    if (!a || b == null || !da || !db) return "";
    var c = 100 * (b * db / (a * da) - 1);
    return (c >= 0.05 ? "+" : c <= -0.05 ? "−" : "") + Math.abs(c).toFixed(1) + "% since " + ya + " after inflation";
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  // the shading: share of property taxes the state's credits paid, latest year
  function share(key, id) {
    var h = (D[key][id] || {}).h; if (!h || !h.length) return null;
    var r = h[h.length - 1];
    return key === "county" ? (r[1] ? 100 * r[2] / r[1] : null) : (r[1] ? 100 * r[2] / r[1] : null);
  }
  function bin(key, v) { if (v == null) return -1; var c = CUTS[key], i = 0; while (i < c.length && v >= c[i]) i++; return i; }

  function load(key, done) {
    if (geo[key]) return done();
    var s = document.createElement("script");
    s.src = GEOFILE[key];
    s.onload = function () { geo[key] = window.LEDGER_GEO; done(); };
    document.head.appendChild(s);
  }

  function draw(key) {
    layer = key;
    var G = geo[key];
    svg.setAttribute("viewBox", G.vb);
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    G.ids.forEach(function (id, i) {
      var p = document.createElementNS(NS, "path");
      p.setAttribute("d", G.d[i]);
      if (!D[key][id]) {                              // a system with no filings here: drawn, not selectable
        p.setAttribute("fill", "#d3d1cd"); p.setAttribute("class", "lm-shape none");
        var t0 = document.createElementNS(NS, "title"); t0.textContent = G.n[i] + ", no figures"; p.appendChild(t0);
        svg.appendChild(p); return;
      }
      var b = bin(key, share(key, id));
      p.setAttribute("fill", b < 0 ? "#f1f0ed" : RAMP[b]);
      p.setAttribute("class", "lm-shape");
      p.setAttribute("tabindex", "0");
      p.setAttribute("role", "button");
      p.setAttribute("aria-label", D.names[key][id]);
      p.dataset.id = id;
      var t = document.createElementNS(NS, "title"); t.textContent = D.names[key][id] + (b < 0 ? "" : ", credits paid " + pct(share(key, id)));
      p.appendChild(t);
      p.addEventListener("click", function () { pick(id); reveal(); });
      p.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(id); } });
      svg.appendChild(p);
    });
    var c = CUTS[key], labs = ["Below " + c[0] + "%"];
    for (var i = 0; i < c.length - 1; i++) labs.push(c[i] + "% to " + c[i + 1] + "%");
    labs.push(c[c.length - 1] + "% or more");
    legend.innerHTML = '<span class="quiet">Share of property taxes paid by state credits, latest year</span>' +
      labs.map(function (l, i) { return '<span class="lg sq" style="--sw:' + RAMP[i] + '">' + l + "</span>"; }).join("") +
      (G.ids.some(function (id) { return !D[key][id]; }) ? '<span class="lg sq" style="--sw:#d3d1cd">No figures</span>' : "");
    list.innerHTML = Object.keys(D.names[key]).sort(function (a, b) { return D.names[key][a].localeCompare(D.names[key][b]); })
      .map(function (id) { return '<option value="' + esc(D.names[key][id]) + '"></option>'; }).join("");
    search.value = "";
    search.setAttribute("placeholder", key === "county" ? "Find a county" : "Find a school district");
    panel.innerHTML = '<p class="quiet">Select ' + (key === "county" ? "a county" : "a school district") + " on the map or find it by name.</p>";
    sel = null;
  }

  function spark(rows, cols, labels, colors) {
    var W = 320, H = 120, P = 6, n = rows.length;
    var vals = []; rows.forEach(function (r) { cols.forEach(function (c) { if (r[c] != null) vals.push(r[c]); }); });
    if (n < 2 || !vals.length) return "";
    var top = Math.max.apply(null, vals) * 1.08, x = function (i) { return P + i * (W - 2 * P) / (n - 1); }, y = function (v) { return H - 18 - v / top * (H - 30); };
    var out = '<svg viewBox="0 0 ' + W + " " + H + '" class="lm-spark" role="img" aria-label="' + esc(labels.join(" and ")) + ", " + rows[0][0] + " to " + rows[n - 1][0] + '">';
    cols.forEach(function (c, k) {
      var d = "", started = false;
      rows.forEach(function (r, i) { if (r[c] == null) { started = false; return; } d += (started ? "L" : "M") + x(i).toFixed(1) + " " + y(r[c]).toFixed(1); started = true; });
      out += '<path d="' + d + '" fill="none" stroke="' + colors[k] + '" stroke-width="2.5"/>';
      var last = rows[n - 1][c]; if (last != null) out += '<circle cx="' + x(n - 1).toFixed(1) + '" cy="' + y(last).toFixed(1) + '" r="3.5" fill="' + colors[k] + '"/>';
    });
    out += '<text x="' + P + '" y="' + (H - 3) + '" class="c-axis">' + rows[0][0] + '</text><text x="' + (W - P) + '" y="' + (H - 3) + '" class="c-axis end">' + rows[n - 1][0] + "</text></svg>";
    out += '<div class="clegend">' + labels.map(function (l, k) { return '<span class="lg ln" style="--sw:' + colors[k] + '">' + esc(l) + "</span>"; }).join("") + "</div>";
    return out;
  }

  function row(label, v, sub) { return "<tr><td>" + label + '</td><td class="num"><b>' + v + "</b>" + (sub ? '<span class="per">' + sub + "</span>" : "") + "</td></tr>"; }

  function countyPanel(id) {
    var X = D.county[id], h = X.h, r = h[h.length - 1], f = h[0], st = D.state.h[D.state.h.length - 1];
    var href = root + "county/" + id + ".html", sh = r[1] ? 100 * r[2] / r[1] : null, ssh = 100 * st[2] / st[1];
    return '<h2 class="lm-name">' + esc(D.names.county[id]) + '</h2><p class="quiet">Tax year ' + r[0] + ". Nebraska Department of Revenue.</p>" +
      '<table class="data lm-now"><tbody>' +
      row("Property taxes levied", m(r[1]), real(f[1], f[0], r[1], r[0])) +
      row("Paid by state credits", m(r[2]), pct(sh) + " of taxes levied, statewide " + pct(ssh)) +
      row("Left for owners", m(r[3]), real(f[3], f[0], r[3], r[0])) +
      row("Taxable valuation", big(r[4]), real(f[4], f[0], r[4], r[0])) +
      row("Average tax rate", r[5] == null ? "n/a" : "$" + r[5].toFixed(2) + " per $100", f[5] == null ? "" : "$" + f[5].toFixed(2) + " in " + f[0]) +
      "</tbody></table>" +
      '<h3 class="sub">Taxes levied and left for owners, ' + f[0] + " to " + r[0] + "</h3>" +
      spark(h, [1, 3], ["Taxes levied", "Left for owners"], ["#1c3457", "#85837f"]) +
      '<p class="note">Lines in dollars of each year. Changes use the Midwest consumer price index. Every taxing authority in the county is counted, from the county itself to schools, cities and districts.</p>' +
      '<p><a class="lm-more" href="' + href + '">Full page for ' + esc(D.names.county[id]) + "</a></p>";
  }

  function systemPanel(id) {
    var X = D.system[id], h = X.h, r = h[h.length - 1], f = h[0];
    var href = root + "system/" + id + ".html", sh = r[1] ? 100 * r[2] / r[1] : null;
    return '<h2 class="lm-name">' + esc(D.names.system[id]) + '</h2><p class="quiet">School year ' + r[0] + ". District Annual Financial Reports and the TEEOSA certification, Nebraska Department of Education.</p>" +
      '<table class="data lm-now"><tbody>' +
      row("General Fund property taxes", m(r[1]), real(f[1], f[0], r[1], r[0])) +
      row("Paid by state credits", m(r[2]), pct(sh) + " of those taxes") +
      row("Paid by local taxpayers", m(r[3]), real(f[3], f[0], r[3], r[0])) +
      row("Taxable valuation", big(r[4]), r[4] == null ? "" : "October " + r[0].slice(0, 4)) +
      row("TEEOSA state aid", m(r[5]), "aid year " + (parseInt(r[0].slice(0, 4), 10) + 1)) +
      row("Students (average daily membership)", r[6] == null ? "n/a" : r[6].toLocaleString("en-US"), chg(f[6], r[6]) ? chg(f[6], r[6]) + " since " + f[0] : "") +
      "</tbody></table>" +
      '<h3 class="sub">Property taxes and what local taxpayers paid, ' + f[0] + " to " + r[0] + "</h3>" +
      spark(h, [1, 3], ["General Fund property taxes", "Paid by local taxpayers"], ["#1c3457", "#85837f"]) +
      '<p class="note">Lines in dollars of each year. Changes use the Midwest consumer price index. The gap between the lines is the state credits.</p>' +
      '<p><a class="lm-more" href="' + href + '">Full page for ' + esc(D.names.system[id]) + "</a></p>";
  }

  function pick(id) {
    sel = id;
    svg.querySelectorAll(".lm-shape.on").forEach(function (p) { p.classList.remove("on"); });
    var p = svg.querySelector('[data-id="' + id + '"]');
    if (p) { p.classList.add("on"); svg.appendChild(p); }
    panel.innerHTML = layer === "county" ? countyPanel(id) : systemPanel(id);
    history.replaceState(null, "", "#" + layer + "-" + id);
  }

  function reveal() {                                 // on a phone the panel sits under the map
    var r = panel.getBoundingClientRect();
    if (r.top > window.innerHeight - 120) panel.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  search.addEventListener("change", function () {
    var names = D.names[layer], v = search.value.trim().toLowerCase();
    var id = Object.keys(names).filter(function (k) { return names[k].toLowerCase() === v; })[0];
    if (id) { pick(id); reveal(); }
  });

  var btns = document.querySelectorAll("[data-layer]");
  function setLayer(key, then) {
    btns.forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.layer === key ? "true" : "false"); });
    load(key, function () { draw(key); if (then) then(); });
  }
  btns.forEach(function (b) { b.addEventListener("click", function () { setLayer(b.dataset.layer); }); });

  var m0 = /^#(county|system)-(.+)$/.exec(location.hash);
  if (m0) setLayer(m0[1], function () { if (D[m0[1]][m0[2]]) pick(m0[2]); });
  else setLayer("county");
})();
