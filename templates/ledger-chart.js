// The front page chart: General Fund net revenues against appropriations, every year since FY1996-97.
// Three views (nominal, adjusted for inflation, per person), three optional layers (transfers out, ending balance
// with the 3% reserve, recessions and laws), and a readout for the year under the pointer. All numbers come from
// the JSON the build writes into the page (scripts/atlas/overview.py); colors come from site.css classes.
(function () {
  var el = document.getElementById("lchart");
  var dataEl = document.getElementById("ledger-data");
  if (!el || !dataEl) return;
  var D = JSON.parse(dataEl.textContent);
  var Y = D.years, CUR = D.cur, N = Y.length;
  var NS = "http://www.w3.org/2000/svg";
  var state = { unit: "nominal", tot: false, bal: false, ev: false, sel: CUR, hov: null };
  var MINUS = "−";

  function val(y, k) {
    var v = y[k];
    if (v === null || v === undefined) return null;
    if (state.unit === "real") return v * y.rf;
    if (state.unit === "person") return v * y.rf * 1e6 / y.pop;
    return v;
  }
  function fmt(v) {
    if (v === null) return "—";
    var s = state.unit === "person" ? "$" + Math.abs(Math.round(v)).toLocaleString("en-US")
      : "$" + Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + "M";
    return (v < 0 ? MINUS : "") + s;
  }
  function signed(v) { return (v >= 0 ? "+" : MINUS) + fmt(Math.abs(v)); }
  function node(tag, attrs, parent) {
    var n = document.createElementNS(NS, tag);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }

  // drawn at the box's own pixel width, so text stays readable on a phone
  var W, H, X0, X1, Y0, Y1, colW, EVERY;
  function size() {
    W = Math.max(300, Math.round(el.clientWidth || 1000));
    H = W < 600 ? 280 : 330; X0 = W < 600 ? 40 : 56; X1 = W - 8; Y0 = H - 40; Y1 = 22;
    colW = (X1 - X0) / N; EVERY = colW < 14 ? 8 : 4;
  }
  function sx(i) { return X0 + (i + 0.5) * colW; }

  function range() {
    var hi = 0, lo = Infinity;
    Y.forEach(function (y) {
      var a = [val(y, "netrev"), val(y, "approps")];
      if (state.tot) a.push(val(y, "approps") + val(y, "transfers"));
      a.forEach(function (v) { hi = Math.max(hi, v); lo = Math.min(lo, v); });
    });
    var step = state.unit === "person" ? 500 : 1000;
    return { top: Math.ceil(hi / step) * step, bot: Math.floor(lo / step) * step, step: step };
  }

  function draw() {
    size();
    el.innerHTML = "";
    var R = range();
    var sy = function (v) { return Y0 - (v - R.bot) / (R.top - R.bot) * (Y0 - Y1); };
    var svg = node("svg", { viewBox: "0 0 " + W + " " + H, class: "lsvg" }, el);
    // estimates zone
    node("rect", { x: (sx(CUR + 1) - colW / 2).toFixed(1), y: 10, width: (X1 - sx(CUR + 1) + colW / 2).toFixed(1), height: Y0 - 10, class: "c-est" }, svg);
    node("text", { x: (sx(CUR + 1) - colW / 2 + 6).toFixed(1), y: 26, class: "c-lab" }, svg).textContent = "Estimates";
    if (state.ev) {
      D.recessions.forEach(function (r) {
        node("rect", { x: (sx(r[0]) - colW / 2).toFixed(1), y: 10, width: ((r[1] - r[0] + 1) * colW).toFixed(1), height: Y0 - 10, class: "c-rec" }, svg);
        node("text", { x: ((sx(r[0]) + sx(r[1])) / 2).toFixed(1), y: 26, class: "c-lab mid" }, svg).textContent = r[2];
      });
    }
    for (var v = R.bot; v <= R.top; v += R.step) {
      node("line", { x1: X0, x2: X1, y1: sy(v).toFixed(1), y2: sy(v).toFixed(1), class: "c-grid" }, svg);
      node("text", { x: X0 - 8, y: (sy(v) + 4).toFixed(1), class: "c-axis end" }, svg).textContent =
        state.unit === "person" ? "$" + v.toLocaleString("en-US") : "$" + (v / 1000).toFixed(0) + "B";
    }
    var rv = Y.map(function (y) { return val(y, "netrev"); }), av = Y.map(function (y) { return val(y, "approps"); });
    var tv = Y.map(function (y) { return val(y, "approps") + val(y, "transfers"); });
    // gap shading, split where the lines cross
    function band(over) {
      var d = "";
      for (var i = 0; i < N - 1; i++) {
        var on0 = over ? av[i] > rv[i] : rv[i] >= av[i], on1 = over ? av[i + 1] > rv[i + 1] : rv[i + 1] >= av[i + 1];
        if (!on0 && !on1) continue;
        var m0 = (av[i] + rv[i]) / 2, m1 = (av[i + 1] + rv[i + 1]) / 2;
        var t0 = on0 ? Math.max(av[i], rv[i]) : m0, b0 = on0 ? Math.min(av[i], rv[i]) : m0;
        var t1 = on1 ? Math.max(av[i + 1], rv[i + 1]) : m1, b1 = on1 ? Math.min(av[i + 1], rv[i + 1]) : m1;
        d += "M" + sx(i) + " " + sy(t0) + "L" + sx(i + 1) + " " + sy(t1) + "L" + sx(i + 1) + " " + sy(b1) + "L" + sx(i) + " " + sy(b0) + "Z";
      }
      return d;
    }
    node("path", { d: band(true), class: "c-gapd" }, svg);
    node("path", { d: band(false), class: "c-gapu" }, svg);
    function line(a, from, to) {
      return a.slice(from, to).map(function (v, i) { return (i ? "L" : "M") + sx(i + from).toFixed(1) + " " + sy(v).toFixed(1); }).join(" ");
    }
    [["c-rev", rv], ["c-app", av]].concat(state.tot ? [["c-tot", tv]] : []).forEach(function (p) {
      node("path", { d: line(p[1], 0, CUR), class: "c-line " + p[0] }, svg);
      node("path", { d: line(p[1], CUR - 1, N), class: "c-line dash " + p[0] }, svg);
    });
    if (state.ev) {
      D.laws.forEach(function (l) {
        node("line", { x1: sx(l[0]), x2: sx(l[0]), y1: 42, y2: Y0, class: "c-law" }, svg);
        node("circle", { cx: sx(l[0]), cy: 42, r: 10, class: "c-lawdot" }, svg);
        node("text", { x: sx(l[0]), y: 46, class: "c-lawn" }, svg).textContent = l[1];
      });
    }
    var cur = node("g", {}, svg);
    function cursor() {
      cur.innerHTML = "";
      var f = state.hov === null ? state.sel : state.hov;
      node("line", { x1: sx(f), x2: sx(f), y1: 10, y2: Y0, class: "c-sel" }, cur);
      node("circle", { cx: sx(f), cy: sy(rv[f]), r: 6, class: "c-dot c-rev" }, cur);
      node("circle", { cx: sx(f), cy: sy(av[f]), r: 6, class: "c-dot c-app" }, cur);
      if (state.tot) node("circle", { cx: sx(f), cy: sy(tv[f]), r: 6, class: "c-dot c-tot" }, cur);
      readout();
    }
    Y.forEach(function (y, i) {
      if (i % EVERY === 1 || i === N - 1) node("text", { x: sx(i), y: H - 16, class: "c-axis mid" }, svg).textContent = "'" + y.fy.slice(7, 9);
    });
    // a column per year on top: pointer and keyboard both read it; a tap or Enter selects it
    Y.forEach(function (y, i) {
      var r = node("rect", { x: (X0 + i * colW).toFixed(1), y: 10, width: colW.toFixed(1), height: Y0 - 10, class: "c-hit", tabindex: 0, role: "button",
        "aria-label": y.fy }, svg);
      r.addEventListener("mouseenter", function () { state.hov = i; cursor(); });
      r.addEventListener("focus", function () { state.hov = i; cursor(); });
      r.addEventListener("click", function () { state.sel = i; state.hov = null; cursor(); });
      r.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); state.sel = i; cursor(); } });
    });
    svg.addEventListener("mouseleave", function () { state.hov = null; cursor(); });
    cursor();
    strip();
    document.querySelector(".lg.tot").hidden = !state.tot;
    document.querySelector(".lg.rec").hidden = !state.ev;
    document.getElementById("lawkey").hidden = !state.ev;
    document.getElementById("lnote").hidden = !(state.ev || state.bal);
    document.getElementById("unitnote").textContent = { nominal: "Dollars of each year.", real: "FY2025-26 dollars (BEA state and local government prices).",
      person: "FY2025-26 dollars per Nebraska resident (Census population)." }[state.unit] + " Dashed lines and the shaded area are estimates.";
  }

  function readout() {
    var f = state.hov === null ? state.sel : state.hov, y = Y[f];
    var r = val(y, "netrev"), a = val(y, "approps"), t = val(y, "transfers");
    var items = [["Net revenues", fmt(r), "rev"], ["Appropriations", fmt(a), "app"], ["Yearly balance", signed(r - a), r - a >= 0 ? "up-text" : "down-text"]];
    if (state.tot) items.push(["Plus transfers out", fmt(a + t), "tot"]);
    if (state.bal) items.push(["Ending balance", fmt(val(y, "end")), y.end < 0 ? "down-text" : ""]);
    var st = { closed: "closed year", current: "current year, latest estimate", estimate: "estimate" }[y.status];
    var box = document.getElementById("readout");
    box.innerHTML = "<div><b class='ry'>" + y.fy + "</b> <span class='quiet'>" + st + "</span>" +
      items.map(function (x) { return " <span class='ri'><span class='quiet'>" + x[0] + "</span> <b class='" + x[2] + "'>" + x[1] + "</b></span>"; }).join("") +
      "</div><a class='ropen' href='years/" + y.fy + ".html'>" + y.fy + " in full</a>";
  }

  function strip() {
    var box = document.getElementById("lstrip");
    box.hidden = !state.bal;
    if (!state.bal) return;
    box.innerHTML = "";
    var ev = Y.map(function (y) { return val(y, "end"); });
    var need = Y.map(function (y) { return y.variance === null ? null : val(y, "end") - (state.unit === "nominal" ? y.variance : state.unit === "real" ? y.variance * y.rf : y.variance * y.rf * 1e6 / y.pop); });
    var hi = Math.max.apply(null, ev.concat(need.filter(function (x) { return x !== null; }))), lo = Math.min.apply(null, ev.concat([0]));
    var sy = function (v) { return 24 + (hi - v) / (hi - lo) * 100; };
    var svg = node("svg", { viewBox: "0 0 " + W + " 132", class: "lsvg" }, box);
    node("text", { x: 0, y: 14, class: "c-lab" }, svg).textContent = "Ending balance and the 3% reserve";
    node("line", { x1: X0, x2: X1, y1: sy(0), y2: sy(0), class: "c-zero" }, svg);
    Y.forEach(function (y, i) {
      var e = ev[i], n = need[i];
      var cls = n === null ? "c-bal first" : e >= n ? "c-bal ok" : "c-bal short";
      node("rect", { x: (sx(i) - colW * 0.35).toFixed(1), y: Math.min(sy(e), sy(0)).toFixed(1), width: (colW * 0.7).toFixed(1),
        height: Math.max(1, Math.abs(sy(e) - sy(0))).toFixed(1), class: cls + (y.status === "closed" ? "" : " est") }, svg);
      if (n !== null) node("line", { x1: (sx(i) - colW * 0.45).toFixed(1), x2: (sx(i) + colW * 0.45).toFixed(1), y1: sy(n), y2: sy(n), class: "c-need" }, svg);
    });
    var key = document.createElement("div");
    key.className = "clegend";
    key.innerHTML = "<span class='lg bal-ok'>At or above the reserve needed</span><span class='lg bal-short'>Below it, at the end of a two-year budget</span>" +
      "<span class='lg bal-first'>First year of a budget (no reserve test)</span><span class='lg rsv'>Balance the Fiscal Office's reserve test needed</span>";
    box.appendChild(key);
  }

  var lawkey = document.getElementById("lawkey");
  lawkey.innerHTML = D.laws.map(function (l) { return "<li><span class='lawn'>" + l[1] + "</span>" + l[2] + "</li>"; }).join("");
  document.querySelectorAll("[data-unit]").forEach(function (b) {
    b.addEventListener("click", function () {
      state.unit = b.dataset.unit;
      document.querySelectorAll("[data-unit]").forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      draw();
    });
  });
  document.querySelectorAll("[data-layer]").forEach(function (b) {
    b.addEventListener("click", function () {
      var k = b.dataset.layer;
      state[k] = !state[k];
      b.setAttribute("aria-pressed", state[k] ? "true" : "false");
      draw();
    });
  });
  var lastW = el.clientWidth;
  window.addEventListener("resize", function () { if (Math.abs(el.clientWidth - lastW) > 20) { lastW = el.clientWidth; draw(); } });
  draw();
})();
