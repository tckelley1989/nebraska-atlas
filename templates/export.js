/* Download any chart on the page as PNG or SVG.
   Finds every chart (an svg with role="img" of class dchart or rsvg, or a .chartcard) and adds a
   "Download this chart" row under it. The download is drawn fresh from what is on screen: the chart
   with its styles written in, its heading, the place the page is about, its legend, its source note,
   and a credit line for the Ledger. Charts built from HTML bars (the story pages) are traced into an svg
   from what the browser drew. Maps have their own downloads (measure.js) and are left alone. */
(function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg";
  var PROPS = ["fill", "stroke", "stroke-width", "stroke-dasharray", "stroke-linecap", "stroke-linejoin", "opacity",
    "fill-opacity", "stroke-opacity", "font-size", "font-weight", "font-family", "font-style", "text-anchor",
    "dominant-baseline", "letter-spacing"];
  var SITE = "The Nebraska Ledger · thenebraskaledger.com";

  function shown(el) {                                // an element's text without its hidden parts (one note per chart view)
    var c = el.cloneNode(true);
    [].slice.call(c.querySelectorAll("[hidden]")).forEach(function (h) { h.remove(); });
    return c.textContent;
  }

  function mk(tag, attrs, text) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    return e;
  }
  function clean(s) { return (s || "").replace(/\s+/g, " ").trim(); }
  function wrap(text, n) {
    var out = [], line = "";
    clean(text).split(" ").forEach(function (w) {
      if ((line + " " + w).trim().length > n && line) { out.push(line); line = w; } else { line = (line + " " + w).trim(); }
    });
    if (line) out.push(line);
    return out;
  }
  var HTMLCHART = ".dbars[role=img], .vbars[role=img], .pbars[role=img], .bars[role=img]";
  function visible(el) { return el && el.getBoundingClientRect().width > 0; }

  /* The chart to export within an anchor: the wide (desktop) drawing when there are two, else the one shown. */
  function chartIn(anchor) {
    if (anchor.matches(HTMLCHART)) return anchor;
    var desk = anchor.querySelector(".w-desk svg[role=img]");
    if (desk) return desk;
    var all = [].slice.call(anchor.querySelectorAll("svg[role=img]")).filter(function (s) { return !s.classList.contains("map"); });
    if (!all.length) {  // a chart drawn by script into a labelled box (the front page history)
      all = [].slice.call(anchor.querySelectorAll("[role=img] svg")).sort(function (a, b) {
        return b.getBoundingClientRect().width - a.getBoundingClientRect().width;
      });
    }
    return all.filter(visible)[0] || all.filter(function (s) { return !s.hasAttribute("hidden"); })[0] || all[0];
  }

  /* A copy of the chart with every computed style written onto it, so it looks the same off the page. */
  function inline(src) {
    var copy = src.cloneNode(true);
    var a = [src].concat([].slice.call(src.querySelectorAll("*")));
    var b = [copy].concat([].slice.call(copy.querySelectorAll("*")));
    var drop = [];
    a.forEach(function (el, i) {
      var cs = getComputedStyle(el), c = b[i];
      if (i > 0 && (el.hasAttribute("hidden") || cs.display === "none" || cs.visibility === "hidden")) { drop.push(c); return; }
      PROPS.forEach(function (p) { var v = cs.getPropertyValue(p); if (v) c.setAttribute(p, v); });
      c.removeAttribute("class");
    });
    drop.forEach(function (c) { if (c.parentNode) c.parentNode.removeChild(c); });
    return copy;
  }

  function heading(anchor) {
    var h = anchor.querySelector("h2, h3");
    if (!h) {
      var sec = anchor.closest("section, .block, .dstep, .ex");
      h = sec && sec.querySelector("h2, h3");
    }
    var t = clean(h ? h.textContent : document.title.split("·")[0]);
    // A chart in one of several side-by-side cards takes the card's own heading too ("Since FY2018-19").
    var card = anchor.closest(".lcard"), sub = card && card.querySelector("h3");
    if (sub && sub !== h && t.indexOf(clean(sub.textContent)) < 0) t += ", " + clean(sub.textContent).replace(/^./, function (c) { return c.toLowerCase(); });
    return t;
  }
  /* The place or year a page is about, on pages about one: a county, a school system, a year, a department. */
  function place(title) {
    if (!/\/(county|system|years)\/|\/spending\/(dept|area)-/.test(location.pathname)) return "";
    var h1 = document.querySelector("h1");
    var t = clean(h1 ? h1.textContent : "");
    return t && title.toLowerCase().indexOf(t.toLowerCase()) < 0 ? t : "";
  }
  /* What the chart shows, in the page's own words: its lead sentence, and the units picked. */
  function lead(anchor) {
    var sec = anchor.closest(".dstep, section, .block") || anchor;
    var p = anchor.querySelector(".dlead") || sec.querySelector(".dlead") || anchor.querySelector(".chead p") || sec.querySelector(".slead");
    var unit = anchor.querySelector(".seg [aria-pressed=true]");
    // Keep the sentences that describe the chart; drop the ones that tell you how to use it on screen.
    var said = (p ? clean(p.textContent) : "").split(/(?<=[.!?])\s+/).filter(function (t) {
      return t && !/\b(point at|tap|hover|click)\b/i.test(t);
    });
    if (unit) said.push(clean(unit.textContent) + ".");
    return said;
  }
  function legend(anchor) {
    var items = [].slice.call(anchor.querySelectorAll(".clegend .lg")).filter(function (s) { return !s.hasAttribute("hidden"); });
    if (!items.length) {
      var next = anchor.nextElementSibling;
      if (next && next.classList.contains("clegend")) items = [].slice.call(next.querySelectorAll(".lg"));
    }
    var sw = anchor.nextElementSibling;  // the story pages' legend: a .legend row of .sw swatches
    while (sw && sw.classList.contains("xrow")) sw = sw.nextElementSibling;
    if (!items.length && sw && sw.classList.contains("legend")) {
      return [].slice.call(sw.children).map(function (d) {
        var b = d.querySelector(".sw");
        return { label: clean(d.textContent), color: b ? getComputedStyle(b).backgroundColor : "", opacity: "1", round: false };
      });
    }
    return items.map(function (s) {
      var b = getComputedStyle(s, "::before");
      var color = b.backgroundColor && b.backgroundColor !== "rgba(0, 0, 0, 0)" ? b.backgroundColor : b.borderTopColor;
      return { label: clean(s.textContent), color: color, opacity: b.opacity || "1", round: s.classList.contains("dot") };
    });
  }
  function source(anchor) {
    if (anchor.getAttribute("data-source")) return clean(anchor.getAttribute("data-source"));
    var ps = [].slice.call(anchor.querySelectorAll("p.note, p.quiet")).filter(function (p) { return !p.closest("[hidden]"); });
    for (var el = anchor.nextElementSibling, n = 0; el && n < 4; el = el.nextElementSibling, n++) {
      if (el.matches("p.note, p.quiet")) ps.push(el);
      if (el.querySelector && el.querySelector("svg[role=img]")) break;
    }
    var SRC = /Source|Fiscal Office|Department of|Revenue|BEA|BLS|Census|Legislature|Treasurer|NDE|Education/;
    var hit = ps.filter(function (p) { return SRC.test(p.textContent); })[0];
    if (!hit) {  // the section's closing note, for a chart that sits inside a card
      var sec = anchor.closest("section, .block");
      hit = sec && [].slice.call(sec.querySelectorAll("p.note")).filter(function (p) { return !p.closest("[hidden]") && SRC.test(p.textContent); }).pop();
    }
    return clean(hit ? shown(hit) : "").replace(/\s*Data$/, "");
  }

  /* An svg traced from a chart built of HTML boxes: every filled box, border and outline becomes a rect or line,
     every word becomes text at the place the browser put it. */
  function paint(c) { return c && c !== "transparent" && !/rgba\([^)]*,\s*0\)$/.test(c) ? c : ""; }
  function snapshot(box) {
    var r0 = box.getBoundingClientRect(), w = r0.width, h = r0.height;
    var out = mk("svg", { viewBox: "0 0 " + w + " " + h, width: w, height: h });
    function alpha(el) { var a = 1; for (var e = el; e && e !== box.parentElement; e = e.parentElement) a *= +getComputedStyle(e).opacity; return a; }
    [box].concat([].slice.call(box.querySelectorAll("*"))).forEach(function (el) {
      var cs = getComputedStyle(el), r = el.getBoundingClientRect();
      if (!r.width || !r.height || cs.visibility === "hidden" || cs.display === "none") return;
      var x = r.left - r0.left, y = r.top - r0.top, a = alpha(el);
      var bg = paint(cs.backgroundColor);
      if (bg && el !== box) out.appendChild(mk("rect", { x: x, y: y, width: r.width, height: r.height, fill: bg, "fill-opacity": a }));
      [["Top", x, y, x + r.width, y], ["Bottom", x, y + r.height, x + r.width, y + r.height],
       ["Left", x, y, x, y + r.height], ["Right", x + r.width, y, x + r.width, y + r.height]].forEach(function (b) {
        var bw = parseFloat(cs["border" + b[0] + "Width"]), bc = paint(cs["border" + b[0] + "Color"]);
        if (bw > 0 && bc && cs["border" + b[0] + "Style"] !== "none") {
          var o = (b[0] === "Right" || b[0] === "Bottom" ? -bw / 2 : bw / 2), hz = b[0] === "Top" || b[0] === "Bottom";
          out.appendChild(mk("line", { x1: b[1] + (hz ? 0 : o), y1: b[2] + (hz ? o : 0), x2: b[3] + (hz ? 0 : o), y2: b[4] + (hz ? o : 0),
            stroke: bc, "stroke-width": bw, "stroke-opacity": a, "stroke-dasharray": cs["border" + b[0] + "Style"] === "dashed" ? "4 3" : "none" }));
        }
      });
      var ow = parseFloat(cs.outlineWidth), oc = paint(cs.outlineColor);
      if (ow > 0 && oc && cs.outlineStyle !== "none")
        out.appendChild(mk("rect", { x: x - ow / 2, y: y - ow / 2, width: r.width + ow, height: r.height + ow, fill: "none", stroke: oc,
          "stroke-width": ow, "stroke-dasharray": cs.outlineStyle === "dashed" ? "3 2" : "none" }));
    });
    var walker = document.createTreeWalker(box, NodeFilter.SHOW_TEXT), t;
    while ((t = walker.nextNode())) {
      if (!t.textContent.trim()) continue;
      var el = t.parentElement, cs = getComputedStyle(el);
      if (cs.visibility === "hidden" || el.closest("[hidden]")) continue;
      var rg = document.createRange(), re = /\S+/g, m;
      while ((m = re.exec(t.textContent))) {  // each word where the browser put it, so wrapped labels keep their lines
        rg.setStart(t, m.index); rg.setEnd(t, m.index + m[0].length);
        var parts = [{ s: m[0], q: rg.getBoundingClientRect() }];
        if (rg.getClientRects().length > 1) {  // a word the browser broke across lines (at a hyphen): one piece per line
          parts = [];
          for (var i = 0; i < m[0].length; i++) {
            rg.setStart(t, m.index + i); rg.setEnd(t, m.index + i + 1);
            var c = rg.getBoundingClientRect(), last = parts[parts.length - 1];
            if (last && Math.abs(last.q.top - c.top) < 2) last.s += m[0][i];
            else parts.push({ s: m[0][i], q: c });
          }
        }
        parts.forEach(function (p) {
          var q = p.q; if (!q.width) return;
          out.appendChild(mk("text", { x: q.left - r0.left, y: q.top - r0.top + q.height * 0.78, "font-size": cs.fontSize,
            "font-weight": cs.fontWeight, "font-family": cs.fontFamily, fill: cs.color, "fill-opacity": alpha(el) }, p.s));
        });
      }
    }
    return out;
  }

  function picture(anchor) {
    var chart = chartIn(anchor), traced = !(chart instanceof SVGElement);
    if (traced) chart = snapshot(chart);
    var cs = getComputedStyle(document.body), ink = cs.color, font = cs.fontFamily;
    var card = getComputedStyle(anchor.closest(".chartcard") || document.body).backgroundColor;
    var near = anchor.querySelector("p.note, p.quiet") || document.querySelector("main p.note, main p.quiet");
    var sub = near ? getComputedStyle(near).color : ink;
    var vb = chart.viewBox && chart.viewBox.baseVal && chart.viewBox.baseVal.width ? chart.viewBox.baseVal
      : { x: 0, y: 0, width: chart.getBoundingClientRect().width, height: chart.getBoundingClientRect().height };
    var W = Math.max(720, Math.min(1200, vb.width)), P = 28, s = W / vb.width, ch = vb.height * s;
    var title = heading(anchor), where = place(title);
    var tl = wrap(title, Math.round(W / 15));
    // The subtitle: the place, then whole sentences of the lead, as many as fit in four lines.
    var per = Math.round(W / 9), said = (where ? [where + "."] : []).concat(lead(anchor)), sl = [];
    for (var k = 1; k <= said.length; k++) {
      var try_ = wrap(said.slice(0, k).join(" "), per);
      if (try_.length > 4) break;
      sl = try_;
    }
    if (!sl.length && said.length) sl = wrap(said[0], per).slice(0, 4);
    var top = P + tl.length * 32 + sl.length * 23 + 14;
    // Legend items flow left to right, each as wide as its own label, and wrap to a new row when the next one won't fit.
    var items = legend(anchor), rowH = 26, legTop = top + ch + 18, lx = 0, ly = 0;
    items.forEach(function (it) {
      var wi = 28 + it.label.length * 8.4 + 28;
      if (lx > 0 && lx + wi > W) { lx = 0; ly++; }
      it.x = lx; it.row = ly; lx += wi;
    });
    var legH = items.length ? (ly + 1) * rowH : 0;
    var foot = wrap(source(anchor), Math.round(W / 7.4)).concat([SITE]);
    var H = legTop + legH + 14 + foot.length * 19 + P, Wt = W + 2 * P;
    var out = mk("svg", { xmlns: NS, width: Wt, height: H, viewBox: "0 0 " + Wt + " " + H, "font-family": font });
    out.appendChild(mk("rect", { width: Wt, height: H, fill: card }));
    tl.forEach(function (l, i) { out.appendChild(mk("text", { x: P, y: P + 24 + i * 32, "font-size": 26, "font-weight": 800, fill: ink }, l)); });
    sl.forEach(function (l, i) { out.appendChild(mk("text", { x: P, y: P + tl.length * 32 + 16 + i * 23, "font-size": 17, fill: sub }, l)); });
    var inner = traced ? chart : inline(chart);
    inner.setAttribute("x", P); inner.setAttribute("y", top); inner.setAttribute("width", W); inner.setAttribute("height", ch);
    inner.setAttribute("viewBox", [vb.x, vb.y, vb.width, vb.height].join(" "));
    inner.removeAttribute("style");
    out.appendChild(inner);
    items.forEach(function (it) {
      var x = P + it.x, y = legTop + it.row * rowH;
      out.appendChild(it.round ? mk("circle", { cx: x + 9, cy: y + 8, r: 6, fill: it.color })
        : mk("rect", { x: x, y: y + 2, width: 20, height: 12, fill: it.color, "fill-opacity": it.opacity }));
      out.appendChild(mk("text", { x: x + 28, y: y + 13, "font-size": 15, fill: ink }, it.label));
    });
    foot.forEach(function (l, i) {
      out.appendChild(mk("text", { x: P, y: legTop + legH + 14 + 13 + i * 19, "font-size": 13, fill: sub,
        "font-weight": i === foot.length - 1 ? 700 : 400 }, l));
    });
    var label = traced ? "" : chart.getAttribute("aria-label") || "", twins = 0;
    document.querySelectorAll(".w-desk svg[role=img], svg.dchart[role=img], svg.rsvg[role=img]").forEach(function (o) {
      if (o.getAttribute("aria-label") === label && !o.closest(".w-phone") && !o.hasAttribute("hidden")) twins++;
    });
    var name = label ? (twins > 1 ? title + " " + label : label) : title;
    return { svg: out, w: Wt, h: H, name: (where ? where + " " : "") + name };
  }

  function save(blob, name) {
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = name;
    document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  }
  function slug(s) { return clean(s).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 80) || "chart"; }

  function download(anchor, f) {
    var pic = picture(anchor), txt = new XMLSerializer().serializeToString(pic.svg), name = slug(pic.name);
    if (f === "svg") return save(new Blob([txt], { type: "image/svg+xml" }), name + ".svg");
    var img = new Image(), scale = 2;
    img.onload = function () {
      var c = document.createElement("canvas");
      c.width = pic.w * scale; c.height = pic.h * scale;
      var x = c.getContext("2d"); x.scale(scale, scale); x.drawImage(img, 0, 0);
      c.toBlob(function (bl) { save(bl, name + ".png"); }, "image/png");
    };
    img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(txt);
  }

  function anchorOf(svg) {
    var card = svg.closest(".chartcard");
    if (card) return card;
    var pair = svg.closest(".w-desk, .w-phone");
    if (pair) return pair.parentElement;
    var box = svg.closest(".scroll");
    return box || svg.parentElement;
  }

  function attach() {
    var seen = new Set();
    document.querySelectorAll("svg.dchart[role=img], svg.rsvg[role=img], .chartcard, " + HTMLCHART).forEach(function (el) {
      var anchor = el.classList.contains("chartcard") || el.matches(HTMLCHART) ? el : anchorOf(el);
      if (seen.has(anchor) || anchor.hasAttribute("data-xport")) return;
      seen.add(anchor);
      if (!chartIn(anchor)) return;
      anchor.setAttribute("data-xport", "");
      var row = document.createElement("p");
      row.className = "dlrow xrow";
      row.innerHTML = '<span class="quiet">Download <button type="button" class="xbtn" data-f="png">PNG</button> or ' +
        '<button type="button" class="xbtn" data-f="svg">SVG</button></span>';
      row.addEventListener("click", function (e) {
        var b = e.target.closest(".xbtn");
        if (b) download(anchor, b.getAttribute("data-f"));
      });
      if (anchor.classList.contains("chartcard")) anchor.appendChild(row);
      else anchor.parentNode.insertBefore(row, anchor.nextSibling);
    });
  }

  attach();
  var timer;
  new MutationObserver(function () { clearTimeout(timer); timer = setTimeout(attach, 300); })
    .observe(document.body, { childList: true, subtree: true });
})();
