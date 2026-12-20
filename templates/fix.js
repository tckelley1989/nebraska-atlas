// Balance the Budget. Every price is in #fix-data (scripts/atlas/fix.py); this file only adds them up.
(function () {
  var L = JSON.parse(document.getElementById("fix-data").textContent);
  var MINUS = "−", B = L.base, state = {};
  function fm(v, d) { d = d === undefined ? 1 : d; return (v < -0.0001 ? MINUS : "") + "$" + Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }) + "M"; }
  function fs(v, d) { return Math.abs(v) < 0.05 ? "$0" : (v > 0 ? "+" : MINUS) + fm(Math.abs(v), d); }
  function pl(v) { return (v > 0 ? "+" : v < 0 ? MINUS : "") + Math.abs(v) + "%"; }
  function tone(v) { return v > 0.05 ? "up" : v < -0.05 ? "down" : ""; }
  function sum(a) { return a.reduce(function (s, x) { return s + x; }, 0); }

  // each lever: id, name, sub, min, max, step, start, label(v), effect(v) -> per-year balance effect (last = FY2028-29), who, oneTime
  var G = [
    { title: "Pending agency requests", note: "Not law yet, but not optional wish lists either: some cover costs of programs already in law. The status sheet counts them, which is how it reaches " + fm(B.variance_sheet, 0) + "; under current law the gap is " + fm(B.variance_law, 0) + ". Funding them adds appropriations.",
      levers: L.requests.map(function (r) { return { id: r.key, name: r.name, sub: fm(r.by[0], 0) + " in " + L.cur + ", then " + fm(r.by[1], 0) + " and " + fm(r.by[2], 0), min: 0, max: 100, step: 10, start: 0,
        label: function (v) { return v + "% funded"; }, minL: "Deny", maxL: "Fund all", who: r.who, kind: "spend", caveat: r.caveat,
        effect: function (v) { return r.by.map(function (b) { return -b * v / 100; }); } }; }) },
    { title: "Taxes", note: "Change what each tax collects. 1% of individual income tax is about " + fm((L.taxes[0].by[0] + L.taxes[0].by[1]) / 100, 0) + " over two years.",
      levers: L.taxes.map(function (t) { return { id: t.key, name: t.name, sub: "Forecast " + fm(t.by[0], 0) + " and " + fm(t.by[1], 0), min: -15, max: 15, step: 1, start: 0, label: pl, minL: "−15%", maxL: "+15%", who: t.who, kind: "tax",
        effect: function (v) { return t.by.map(function (b) { return b * v / 100; }); } }; }) },
    { title: "Door 1 · Appropriations to departments", note: "Spending a budget bill authorizes for an agency from the General Fund. Raise or cut each department from the forecast.",
      levers: L.depts.map(function (d) { return { id: d.key, name: d.name, sub: fm(d.now, 0) + " in " + L.cur, min: -15, max: 10, step: 1, start: 0, label: pl, minL: "−15%", maxL: "+10%", who: d.who, kind: "spend", caveat: d.caveat,
        effect: function (v) { return d.by.map(function (b) { return -b * v / 100; }); } }; }) },
    { title: "Door 2 · Cash transfers to other funds", note: "Cash a law sends out of the General Fund to a fund that pays credits or aid. It leaves the General Fund the same as an appropriation. −100% skips the transfer.",
      levers: L.funds.map(function (f) { return { id: f.key, name: f.name, sub: "Scheduled " + fm(f.by[0], 0) + " and " + fm(f.by[1], 0), min: -100, max: 20, step: 5, start: 0, label: pl, minL: "−100%", maxL: "+20%", who: f.who, kind: "spend", caveat: f.caveat,
        effect: function (v) { return f.by.map(function (b) { return -b * v / 100; }); } }; }) },
    { title: "One-time money", note: "Closes this budget only. It does not repeat, so on its own it does nothing for the budget after.",
      levers: [{ id: "cr", name: "Draw on the Cash Reserve", sub: "Projected at " + fm(L.reserve, 0) + " in June 2029", min: 0, max: Math.floor(L.reserve / 25) * 25, step: 25, start: 0,
        label: function (v) { return "$" + v + "M"; }, minL: "$0", maxL: "$" + Math.floor(L.reserve / 25) * 25 + "M", who: "The Cash Reserve", kind: "reserve", oneTime: true,
        effect: function (v) { return [v, 0]; } }] }];
  var ALL = [].concat.apply([], G.map(function (g) { return g.levers; }));

  var root = document.getElementById("groups");
  G.forEach(function (g, gi) {
    var box = document.createElement("section"); box.className = "fixbox";
    box.innerHTML = "<div class='ghead'><h3>" + g.title + "</h3><b class='num' id='gt" + gi + "'></b></div><p class='note'>" + g.note + "</p>";
    g.levers.forEach(function (l) {
      var row = document.createElement("div"); row.className = "lever";
      row.innerHTML = "<div class='ln'><b>" + l.name + "</b><span class='quiet'>" + l.sub + "</span>" + (l.caveat ? "<span class='caveat'>" + l.caveat + "</span>" : "") + "</div>" +
        "<div class='lr'><input type='range' id='" + l.id + "' min='" + l.min + "' max='" + l.max + "' step='" + l.step + "' value='" + l.start + "' aria-label='" + l.name + "'>" +
        "<div class='rl'><span>" + l.minL + "</span><b id='" + l.id + "_v'></b><span>" + l.maxL + "</span></div></div><b class='num le' id='" + l.id + "_e'></b>";
      box.appendChild(row);
      row.querySelector("input").addEventListener("input", function (e) { state[l.id] = Number(e.target.value); draw(); });
    });
    root.appendChild(box);
  });

  function draw() {
    var delta = 0, ong = 0, who = {};
    G.forEach(function (g, gi) {
      var gt = 0;
      g.levers.forEach(function (l) {
        var v = state[l.id] === undefined ? l.start : state[l.id];
        document.getElementById(l.id).value = v;
        var eff = l.effect(v), tot = sum(eff);
        gt += tot; delta += tot;
        if (!l.oneTime) ong += eff[eff.length - 1];
        document.getElementById(l.id + "_v").textContent = l.label(v);
        var e = document.getElementById(l.id + "_e"); e.textContent = fs(tot); e.className = "num le " + tone(tot) + "-text";
        if (Math.abs(tot) >= 0.05) who[l.who] = { v: (who[l.who] ? who[l.who].v : 0) + tot, kind: l.kind };
      });
      var t = document.getElementById("gt" + gi); t.textContent = fs(gt); t.className = "num " + tone(gt) + "-text";
    });
    var after = B.variance_law + delta, onga = B.ongoing_law + ong;
    var sv = document.getElementById("sv"); sv.textContent = fs(after, 0); sv.className = "sv num " + (after >= 0 ? "pass" : "fail");
    document.getElementById("ssub").textContent = after >= 0 ? "above the 3% minimum reserve in June 2029. The budget passes." :
      "short of the 3% minimum reserve in June 2029. Current law starts at " + fm(B.variance_law, 0) + ".";
    var lo = -2500, hi = 1000, x = function (v) { return (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo) * 100; };
    var mf = document.getElementById("mf"); mf.style.left = Math.min(x(after), x(0)) + "%"; mf.style.width = Math.max(0.5, Math.abs(x(after) - x(0))) + "%";
    mf.className = "mf " + (after >= 0 ? "pass" : "fail");
    var tests = [[after >= 0, "Meets the reserve in June 2029", after >= 0 ? "The two-year budget ends with at least the minimum." : "Still " + fm(-after, 0) + " short."],
      [onga >= 0, "Balanced in FY2028-29 without one-time money", "Yearly balance in FY2028-29: " + fs(onga, 0) + ". " + (onga >= 0 ? "Revenue covers both doors going into the next budget." : "The next budget would open with this hole.")]];
    document.getElementById("tests").innerHTML = tests.map(function (t) {
      return "<div class='test'><span class='mk " + (t[0] ? "pass" : "fail") + "'>" + (t[0] ? "✓" : "✗") + "</span><div><b>" + t[1] + "</b><br><span>" + t[2] + "</span></div></div>"; }).join("");
    var ks = Object.keys(who).sort(function (a, b) { return Math.abs(who[b].v) - Math.abs(who[a].v); });
    document.getElementById("who").innerHTML = ks.length ? ks.map(function (k) {
      var w = who[k], verb = w.kind === "tax" ? (w.v > 0 ? " pay more" : " pay less") : w.kind === "reserve" ? " drawn down" : (w.v > 0 ? " get less" : " get more");
      return "<div class='wrow'><span>" + k + verb + "</span><b class='num " + (w.v > 0 ? "down" : "up") + "-text'>" + fm(Math.abs(w.v)) + "</b></div>"; }).join("") :
      "<p class='quiet'>Nothing yet. Move a lever.</p>";
  }
  var P = {
    cut5: function () { var o = {}; L.depts.forEach(function (d) { o[d.key] = -5; }); return o; },
    half: function () { var o = {}; L.funds.forEach(function (f) { o[f.key] = -50; }); return o; },
    tax5: function () { return { t_individual: 5, t_sales: 5 }; },
    reserve: function () { var o = { cr: Math.floor(L.reserve / 25) * 25 }; L.depts.forEach(function (d) { o[d.key] = -3; }); return o; } };
  document.querySelectorAll("[data-preset]").forEach(function (b) { b.addEventListener("click", function () { state = P[b.dataset.preset](); draw(); }); });
  document.getElementById("reset").addEventListener("click", function () { state = {}; draw(); });
  draw();
})();
