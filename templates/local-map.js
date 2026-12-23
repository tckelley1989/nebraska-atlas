/* The Local map. Pick a kind of local government, pick one on the map or by name, and read its overview.
   Counties and school districts use the measure pages' shared geometry (geo-county.js, geo-system.js) and figures in
   local-map-data.js (window.LOCAL_MAP). Cities and villages, NRDs, ESUs and community college areas use geo-local.js
   (window.GEOLOCAL) and local-sub-data.js (window.LOCAL_SUB). Fire, township and other districts have no statewide
   boundaries: local-other-data.js (window.LOCAL_OTHER) feeds a search, not the map. Every file loads once, when first needed. */
(function () {
  var D = window.LOCAL_MAP, box = document.getElementById("lmapbox");
  if (!D || !box) return;
  var root = box.getAttribute("data-root");
  var svg = document.getElementById("lmap"), panel = document.getElementById("lpanel");
  var search = document.getElementById("lsearch"), list = document.getElementById("lnames");
  var legend = document.getElementById("llegend"), mapcol = document.getElementById("lmapcol"), about = document.getElementById("labout");
  var NS = "http://www.w3.org/2000/svg", layer = null, sel = null, loaded = {};
  var RAMP = ["#d1d9a4", "#8fc090", "#4aa391", "#188087", "#0f5a77", "#1c3457"];   // teal ramp, descriptive measures
  var CUTS = { county: [15, 20, 25, 30, 35], system: [10, 20, 30, 40, 50] };
  var SUBLAYERS = { city: 1, nrd: 1, esu: 1, cc: 1 };
  var FILES = { county: ["geo-county"], system: ["geo-system"], city: ["geo-county", "geo-local", "local-sub-data"],
                nrd: ["geo-local", "local-sub-data"], esu: ["geo-local", "local-sub-data"], cc: ["geo-local", "local-sub-data"],
                other: ["local-other-data"] };
  var WHAT = { county: "a county", system: "a school district", city: "a city or village", nrd: "a natural resources district",
               esu: "an educational service unit", cc: "a community college area", other: "a fire, township or other district" };
  var FIND = { county: "Find a county", system: "Find a school district", city: "Find a city or village", nrd: "Find an NRD",
               esu: "Find an ESU", cc: "Find a community college area", other: "Find a district by name or county" };
  var NOTE = {
    city: "Cities and villages are drawn at their Census boundaries, so most are small. Boelus has no Census boundary. Find it by name.",
    cc: "Community college areas follow county lines under Neb. Rev. Stat. 85-1504, except Cherry and Boone, which statute splits by precincts as they stood in 1975. Those two splits are drawn from today's precincts and are approximate.",
    other: "Fire districts, townships, sanitary improvement districts, cemeteries, agricultural societies, airports, hospitals and other districts levy property taxes but have no statewide boundary map. Find one by name or by county."
  };

  function money(v) {
    if (v == null) return "n/a";
    var a = Math.abs(v), s = v < 0 ? "−" : "";
    if (a >= 1e9) return s + "$" + (a / 1e9).toFixed(2) + " billion";
    if (a >= 1e6) return s + "$" + (a / 1e6).toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + "M";
    return s + "$" + Math.round(a).toLocaleString("en-US");
  }
  function pct(v) { return v == null ? "n/a" : v.toFixed(1) + "%"; }
  function chg(a, b) { if (!a || b == null) return ""; var c = 100 * (b / a - 1); return (c >= 0.05 ? "+" : c <= -0.05 ? "−" : "") + Math.abs(c).toFixed(1) + "%"; }
  function ty(y) { return typeof y === "number" ? y : parseInt(y.slice(0, 4), 10); }   // school year 2024-25 = tax year 2024
  function real(a, ya, b, yb) {                       // change after inflation, Midwest CPI-U
    var da = D.defl[ty(ya)], db = D.defl[ty(yb)];
    if (!a || b == null || !da || !db) return "";
    var c = 100 * (b * db / (a * da) - 1);
    return (c >= 0.05 ? "+" : c <= -0.05 ? "−" : "") + Math.abs(c).toFixed(1) + "% since " + ya + " after inflation";
  }
  function per100(levied, value) { return value ? 100 * levied / value : null; }
  function rate(v) { return v == null ? "n/a" : "$" + v.toFixed(4) + " per $100"; }   // Revenue publishes six decimals
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function cname(f) { return (D.names.county[f] || f).replace(/ County$/, ""); }

  function load(key, done) {
    var need = FILES[key].filter(function (f) { return !loaded[f]; }), left = need.length;
    if (!left) return done();
    panel.innerHTML = '<p class="quiet">Loading.</p>';
    need.forEach(function (f) {
      var s = document.createElement("script");
      s.src = box.getAttribute("data-" + f);
      s.onload = function () {
        loaded[f] = f === "geo-county" || f === "geo-system" ? window.LEDGER_GEO : true;
        if (--left === 0) done();
      };
      document.head.appendChild(s);
    });
  }

  // ---------------------------------------------------------------- what each layer holds
  function share(key, id) {                            // counties and districts: share of taxes paid by state credits
    var h = (D[key][id] || {}).h; if (!h || !h.length) return null;
    var r = h[h.length - 1];
    return r[1] ? 100 * r[2] / r[1] : null;
  }
  function items(key) {                                // {id: {name, shade, path, has}} for the map and the search
    var out = {};
    if (key === "county" || key === "system") {
      var G = loaded["geo-" + key];
      G.ids.forEach(function (id, i) { out[id] = { name: D[key][id] ? D.names[key][id] : G.n[i], path: G.d[i], has: !!D[key][id], shade: share(key, id) }; });
    } else if (SUBLAYERS[key]) {
      var L = window.LOCAL_SUB.layers[key], P = window.GEOLOCAL.layers[key];
      Object.keys(L).forEach(function (id) {
        var it = L[id], h = it.h[it.h.length - 1];
        out[id] = { name: it.n, path: it.geo ? P[it.geo] : null, has: true, shade: per100(h[1], h[2]) };
      });
    } else {
      var O = window.LOCAL_OTHER;
      Object.keys(O).forEach(function (id) {
        out[id] = { name: O[id].n + " (" + O[id].c.map(function (c) { return cname(c[0]); }).join(", ") + ")", has: true };
      });
    }
    return out;
  }
  function cutsFor(key, all) {                          // other layers: sextiles of the tax rate, rounded
    if (CUTS[key]) return CUTS[key];
    var v = Object.keys(all).map(function (k) { return all[k].shade; }).filter(function (x) { return x != null; }).sort(function (a, b) { return a - b; });
    var dp = v[v.length - 1] < 0.1 ? 3 : 2, c = [];
    for (var i = 1; i < 6; i++) {
      var q = +v[Math.floor(i * v.length / 6)].toFixed(dp);
      if (!c.length || q > c[c.length - 1]) c.push(q);
    }
    return c;
  }
  function bin(c, v) { if (v == null) return -1; var i = 0; while (i < c.length && v >= c[i]) i++; return i; }

  // ---------------------------------------------------------------- drawing
  var all = {};
  function path(d, fill, cls) {
    var p = document.createElementNS(NS, "path");
    p.setAttribute("d", d); p.setAttribute("fill", fill); p.setAttribute("class", cls);
    return p;
  }
  function draw(key) {
    layer = key; sel = null;
    all = items(key);
    var mapped = key !== "other";
    mapcol.hidden = !mapped;
    about.textContent = NOTE[key] || ""; about.hidden = !NOTE[key];
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    legend.innerHTML = "";
    if (mapped) {
      svg.setAttribute("viewBox", key === "county" || key === "system" ? loaded["geo-" + key].vb : window.GEOLOCAL.viewBox);
      if (key === "city") {                             // county outlines under the small city shapes
        loaded["geo-county"].d.forEach(function (d) { svg.appendChild(path(d, "#f1f0ed", "lm-base")); });
      }
      var c = cutsFor(key, all), none = false;
      Object.keys(all).forEach(function (id) {
        var it = all[id];
        if (!it.path) return;
        var b = it.has ? bin(c, it.shade) : -1;
        var p = path(it.path, b < 0 ? "#d3d1cd" : RAMP[b], "lm-shape" + (it.has ? "" : " none"));
        var t = document.createElementNS(NS, "title"); t.textContent = it.name + (it.has ? "" : ", no figures"); p.appendChild(t);
        if (!it.has) { none = true; svg.appendChild(p); return; }
        p.setAttribute("tabindex", "0"); p.setAttribute("role", "button"); p.setAttribute("aria-label", it.name);
        p.dataset.id = id;
        p.addEventListener("click", function () { pick(id); reveal(); });
        p.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(id); } });
        svg.appendChild(p);
      });
      var fmt = CUTS[key] ? function (x) { return x + "%"; } : function (x) { return "$" + x; };
      var labs = ["Below " + fmt(c[0])];
      for (var i = 0; i < c.length - 1; i++) labs.push(fmt(c[i]) + " to " + fmt(c[i + 1]));
      labs.push(fmt(c[c.length - 1]) + " or more");
      var head = CUTS[key] ? "Share of property taxes paid by state credits, latest year"
                           : "Tax rate per $100 of taxable valuation, tax year " + window.LOCAL_SUB.years[1];
      legend.innerHTML = '<span class="quiet">' + head + "</span>" +
        labs.map(function (l, i) { return '<span class="lg sq" style="--sw:' + RAMP[i] + '">' + l + "</span>"; }).join("") +
        (none ? '<span class="lg sq" style="--sw:#d3d1cd">No figures</span>' : "");
    }
    var ids = Object.keys(all).filter(function (id) { return all[id].has; });
    ids.sort(function (a, b) { return all[a].name.localeCompare(all[b].name); });
    list.innerHTML = ids.map(function (id) { return '<option value="' + esc(all[id].name) + '"></option>'; }).join("");
    search.value = "";
    search.setAttribute("placeholder", FIND[key]);
    panel.innerHTML = '<p class="quiet">' + (mapped ? "Select " + WHAT[key] + " on the map or find it by name." : "Find " + WHAT[key] + " by name.") +
      (key === "other" ? " " + ids.length.toLocaleString("en-US") + " in all." : "") + "</p>";
  }

  // ---------------------------------------------------------------- overviews
  function spark(rows, cols, labels, colors) {
    var W = 320, H = 120, P = 6, n = rows.length;
    var vals = []; rows.forEach(function (r) { cols.forEach(function (c) { if (r[c] != null) vals.push(r[c]); }); });
    if (n < 2 || !vals.length) return "";
    var top = Math.max.apply(null, vals) * 1.08 || 1, x = function (i) { return P + i * (W - 2 * P) / (n - 1); }, y = function (v) { return H - 18 - v / top * (H - 30); };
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
      row("Property taxes levied", money(r[1]), real(f[1], f[0], r[1], r[0])) +
      row("Paid by state credits", money(r[2]), pct(sh) + " of taxes levied, statewide " + pct(ssh)) +
      row("Left for owners", money(r[3]), real(f[3], f[0], r[3], r[0])) +
      row("Taxable valuation", money(r[4]), real(f[4], f[0], r[4], r[0])) +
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
      row("General Fund property taxes", money(r[1]), real(f[1], f[0], r[1], r[0])) +
      row("Paid by state credits", money(r[2]), pct(sh) + " of those taxes") +
      row("Paid by local taxpayers", money(r[3]), real(f[3], f[0], r[3], r[0])) +
      row("Taxable valuation", money(r[4]), r[4] == null ? "" : "October " + r[0].slice(0, 4)) +
      row("TEEOSA state aid", money(r[5]), "aid year " + (parseInt(r[0].slice(0, 4), 10) + 1)) +
      row("Students (average daily membership)", r[6] == null ? "n/a" : r[6].toLocaleString("en-US"), chg(f[6], r[6]) ? chg(f[6], r[6]) + " since " + f[0] : "") +
      "</tbody></table>" +
      '<h3 class="sub">Property taxes and what local taxpayers paid, ' + f[0] + " to " + r[0] + "</h3>" +
      spark(h, [1, 3], ["General Fund property taxes", "Paid by local taxpayers"], ["#1c3457", "#85837f"]) +
      '<p class="note">Lines in dollars of each year. Changes use the Midwest consumer price index. The gap between the lines is the state credits.</p>' +
      '<p><a class="lm-more" href="' + href + '">Full page for ' + esc(D.names.system[id]) + "</a></p>";
  }

  function subPanel(it, kind) {                       // any subdivision from Revenue's Reference List
    var h = it.h, r = h[h.length - 1], f = h[0], since = f[0] < r[0];
    var counties = it.c.length > 1 ? '<h3 class="sub">By county, tax year ' + r[0] + '</h3><table class="data lm-now"><tbody>' +
      it.c.slice(0, 12).map(function (c) { return row(esc(cname(c[0])), money(c[1]), r[1] ? pct(100 * c[1] / r[1]) + " of the total" : ""); }).join("") +
      (it.c.length > 12 ? '<tr><td colspan="2" class="quiet">and ' + (it.c.length - 12) + " more counties</td></tr>" : "") + "</tbody></table>"
      : '<p class="quiet">In ' + esc(cname(it.c[0][0])) + " County.</p>";
    return '<h2 class="lm-name">' + esc(it.n) + '</h2><p class="quiet">' + (kind ? esc(kind) + ". " : "") + "Tax year " + r[0] +
      ". Nebraska Department of Revenue, Property Assessment Division.</p>" +
      '<table class="data lm-now"><tbody>' +
      row("Property taxes levied", money(r[1]), since ? real(f[1], f[0], r[1], r[0]) : "") +
      row("Taxable valuation", money(r[2]), since ? real(f[2], f[0], r[2], r[0]) : "") +
      row("Tax rate", rate(per100(r[1], r[2])), since ? rate(per100(f[1], f[2])) + " in " + f[0] : "") +
      "</tbody></table>" + counties +
      (h.length > 1 ? '<h3 class="sub">Property taxes levied, ' + f[0] + " to " + r[0] + "</h3>" +
        spark(h.map(function (x) { return [x[0], x[1]]; }), [1], ["Taxes levied"], ["#1c3457"]) +
        '<p class="note">Line in dollars of each year. Changes use the Midwest consumer price index.</p>' : "");
  }

  function pick(id) {
    sel = id;
    svg.querySelectorAll(".lm-shape.on").forEach(function (p) { p.classList.remove("on"); });
    var p = svg.querySelector('[data-id="' + id + '"]');
    if (p) { p.classList.add("on"); svg.appendChild(p); }
    panel.innerHTML = layer === "county" ? countyPanel(id) : layer === "system" ? systemPanel(id)
      : layer === "other" ? subPanel(window.LOCAL_OTHER[id], window.LOCAL_OTHER[id].t) : subPanel(window.LOCAL_SUB.layers[layer][id], "");
    history.replaceState(null, "", "#" + layer + "-" + id);
  }

  function reveal() {                                 // on a phone the panel sits under the map
    var r = panel.getBoundingClientRect();
    if (r.top > window.innerHeight - 120) panel.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  search.addEventListener("change", function () {
    var v = search.value.trim().toLowerCase();
    var id = Object.keys(all).filter(function (k) { return all[k].has && all[k].name.toLowerCase() === v; })[0];
    if (id) { pick(id); reveal(); }
  });

  var btns = document.querySelectorAll("[data-layer]");
  function setLayer(key, then) {
    btns.forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.layer === key ? "true" : "false"); });
    load(key, function () { draw(key); if (then) then(); });
  }
  btns.forEach(function (b) { b.addEventListener("click", function () { setLayer(b.dataset.layer); }); });

  var m0 = /^#(county|system|city|nrd|esu|cc|other)-(.+)$/.exec(location.hash);
  if (m0) setLayer(m0[1], function () { if (all[m0[2]] && all[m0[2]].has) pick(m0[2]); });
  else setLayer("county");
})();
