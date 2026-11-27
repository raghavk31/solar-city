// Solar City results page. All numbers come from data/*.json, written by src/build_site.py.
(function () {
  "use strict";

  var ACCENT = "#c2410c", INK = "#161616", GREY = "#c9c5bb", RULE = "#d8d4ca";

  function f2(x) { return x == null ? "n/a" : (Math.round(x * 100 + 1e-9) / 100).toFixed(2); }
  // whole percent, halves rounded to even, as in reports/PHASE4_results.md (3 of 24 = 12%)
  function pct(k, n) {
    if (!n) return "n/a";
    var x = 100 * k / n, f = Math.floor(x), d = x - f;
    var r = Math.abs(d - 0.5) < 1e-9 ? (f % 2 === 0 ? f : f + 1) : Math.round(x);
    return r + "%";
  }
  function el(tag, attrs, html) {
    var e = document.createElement(tag);
    if (attrs) for (var a in attrs) e.setAttribute(a, attrs[a]);
    if (html != null) e.innerHTML = html;
    return e;
  }
  function getJSON(p) {
    return fetch(p).then(function (r) {
      if (!r.ok) throw new Error(p + ": " + r.status);
      return r.json();
    });
  }

  Promise.all([getJSON("data/summary.json"), getJSON("data/runs.json"), getJSON("data/sweeps.json"),
               getJSON("data/cells.geojson")])
    .then(function (d) {
      var S = d[0], R = d[1], SW = d[2], CELLS = d[3];
      var runs = R.runs, byKey = {};
      runs.forEach(function (r) { byKey[r.key] = r; });
      fillText(S, byKey);
      tableDefault(runs, S.best_run);
      tableHeldout(runs);
      tableTags(R);
      cats(S, runs, R);
      curves(runs, SW, S.best_run);
      map(CELLS, runs, S.best_run);
      gallery(S);
    })
    .catch(function (e) {
      console.error(e);
      document.querySelector("main").insertBefore(
        el("p", { "class": "note" }, "Could not load the data files. Serve this folder over HTTP rather than opening the file directly."),
        document.querySelector("main").firstChild);
    });

  function fillText(S, byKey) {
    var b = byKey[S.best_run], c = S.census;
    var bestSweep = Math.max.apply(null, Object.keys(byKey).map(function (k) { return byKey[k].best_sweep.f1; }));
    var v = {
      area: c.area_km2.toFixed(2), pv: c.pv, pv_excl_blur: c.pv_excl_blur, blur: c.blur,
      best_recall: f2(b.default.recall), best_precision: f2(b.default.precision),
      best_label: b.label, best_found: b.default.tp_marks,
      ho_min: f2(S.heldout_f1_min), ho_max: f2(S.heldout_f1_max),
      off_n: S.official.installations, off_section: S.official.section.replace(/, APCPDCL$/, ""),
      off_date: S.official.as_on, off_caveat: S.official.caveat,
      buffer: S.buffer_m, checked_total: S.checked.total, wh: c.water_heater,
      wh_max: S.max_census_wh_hit_any_threshold === 1 ? "one" : S.max_census_wh_hit_any_threshold,
      pv_clicks: c.pv_clicks, wh_clicks: c.water_heater_clicks, unsure_clicks: c.unsure_clicks,
      small: c.tags.filter(function (t) { return t.tag === "small"; })[0].arrays,
      unsure: c.unsure, cells: c.cells.toLocaleString("en-GB"), census_missed: c.census_missed_min,
      best_sweep_f1: f2(bestSweep), built: S.built
    };
    document.querySelectorAll("[data-k]").forEach(function (n) {
      var k = n.getAttribute("data-k");
      if (v[k] != null) n.textContent = v[k];
    });
    if (!S.built) document.querySelector("footer .built").hidden = true;
    var cr = document.getElementById("credit-imagery");
    if (!S.imagery_attribution) return;   // keep the text written in the page
    var lic = "https://creativecommons.org/licenses/by/4.0/";
    var parts = S.imagery_attribution.split(lic);
    cr.textContent = parts[0];
    if (parts.length > 1) {
      cr.appendChild(el("a", { href: lic }, lic));
      cr.appendChild(document.createTextNode(parts[1]));
    }
    cr.appendChild(document.createTextNode(" Source: "));
    cr.appendChild(el("a", { href: "https://map.openaerialmap.org/" }, "map.openaerialmap.org"));
    cr.appendChild(document.createTextNode("."));
  }

  function table(id, head, rows, rowClass) {
    var t = document.getElementById(id);
    var h = "<thead><tr>" + head.map(function (x) { return "<th" + (x.cls ? ' class="' + x.cls + '"' : "") + ">" + x.t + "</th>"; }).join("") + "</tr></thead><tbody>";
    rows.forEach(function (r, i) {
      h += "<tr" + (rowClass && rowClass(i) ? ' class="' + rowClass(i) + '"' : "") + ">" +
        r.map(function (x, j) { return "<td" + (head[j].cls ? ' class="' + head[j].cls + '"' : "") + ">" + x + "</td>"; }).join("") + "</tr>";
    });
    t.innerHTML = h + "</tbody>";
  }

  function runCell(r) {
    var name = r.label.split(", ")[0].replace("NREL", "NREL Panel-Segmentation");
    return name + '<span class="sub">' + r.pixel + ", " + r.role + "</span>";
  }

  function tableDefault(runs, best) {
    table("t-default",
      [{ t: "Model" }, { t: "Threshold" }, { t: "Detections" }, { t: "Precision" }, { t: "Recall" }, { t: "Found" }, { t: "F1" }],
      runs.map(function (r) {
        var d = r.default;
        return [runCell(r), r.threshold, d.n_obj, f2(d.precision), f2(d.recall), d.tp_marks + " of " + d.n_gt_pv, f2(d.f1)];
      }),
      function (i) { return runs[i].key === best ? "hl" : ""; });
  }

  function tableHeldout(runs) {
    table("t-heldout",
      [{ t: "Model" }, { t: "Test F1<span class=\"sub\">half 1, tuned on 0</span>" },
       { t: "Test F1<span class=\"sub\">half 0, tuned on 1</span>" }, { t: "Thresholds chosen" }],
      runs.map(function (r) {
        var a = r.heldout.filter(function (h) { return h.tune_half === 0; })[0];
        var b = r.heldout.filter(function (h) { return h.tune_half === 1; })[0];
        return [runCell(r), f2(a.test_f1), f2(b.test_f1), a.threshold.toFixed(2) + ", " + b.threshold.toFixed(2)];
      }));
  }

  function tableTags(R) {
    var shown = R.runs.filter(function (r) { return r.key.indexOf("roofpedia_0p5725") !== 0; });
    var head = [{ t: "Tag" }].concat(shown.map(function (r) { return { t: r.label.replace(", ", "<span class=\"sub\">") + "</span>" }; }));
    var rows = R.tag_order.map(function (tag) {
      var n = shown[0].by_tag[tag].arrays;
      return [R.tag_labels[tag] + '<span class="sub">' + n + " installations</span>"].concat(shown.map(function (r) {
        var t = r.by_tag[tag];
        return t.found ? t.found + " (" + pct(t.found, t.arrays) + ")" : "0";
      }));
    });
    table("t-tags", head, rows);
    var none = R.runs.filter(function (r) { return r.key.indexOf("roofpedia_0p5725") === 0; })
      .every(function (r) { return r.default.tp_marks === 0; });
    if (none) document.getElementById("t-tags").insertAdjacentHTML("afterend",
      '<p class="note">Roofpedia at 0.57&nbsp;m finds none in any group. Without the blurred installations, ' +
      R.runs.filter(function (r) { return r.key === "nrel_0p30"; }).map(function (r) {
        return "NREL at 0.30&nbsp;m finds " + r.found_excl_blur + " of " + r.arrays_excl_blur + " (" + pct(r.found_excl_blur, r.arrays_excl_blur) + ")";
      })[0] + ".</p>");
  }

  function cats(S, runs, R) {
    var box = document.getElementById("c-cats");
    var max = Math.max.apply(null, S.checked.categories.map(function (c) { return c.count; }));
    S.checked.categories.forEach(function (c) {
      var row = el("div", { "class": "bar-row" + (c.key === "water_heater" ? " wh" : "") });
      row.innerHTML = '<div class="name">' + c.label + '</div><div class="track"><div class="fill" style="width:' +
        (100 * c.count / max) + '%"></div></div><div class="n">' + c.count + "</div>";
      box.appendChild(row);
    });
    var order = ["water_heater", "dark_surface", "sheet_roof", "tarpaulin", "vegetation_ground"];
    var L = R.category_labels;
    var head = [{ t: "Model" }].concat(order.map(function (k) {
      return { t: L[k].replace(", shadow or wet surface", "<span class=\"sub\">shadow or wet</span>"), cls: k === "water_heater" ? "wh" : "" };
    })).concat([{ t: "PV the census missed" }, { t: "Unsure<span class=\"sub\">left out</span>" }]);
    table("t-cats", head, runs.map(function (r) {
      return [runCell(r)].concat(order.map(function (k) { return r.fp_by_category[k] || 0; }))
        .concat([r.default.census_miss, r.default.excluded_unsure]);
    }));
  }

  // ------------------------------------------------------------------ charts (plain SVG)
  function svgChart(box, opt) {
    var W = 360, H = 250, m = { l: 44, r: 12, t: 10, b: 40 };
    var iw = W - m.l - m.r, ih = H - m.t - m.b;
    function X(v) { return m.l + (v - opt.x[0]) / (opt.x[1] - opt.x[0]) * iw; }
    function Y(v) { return m.t + ih - (v - opt.y[0]) / (opt.y[1] - opt.y[0]) * ih; }
    var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + opt.aria + '">';
    opt.yt.forEach(function (t) {
      s += '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + Y(t) + '" y2="' + Y(t) + '" stroke="' + (t === 0 ? RULE : "#ebe8e0") + '"/>';
      s += '<text x="' + (m.l - 6) + '" y="' + (Y(t) + 4) + '" text-anchor="end">' + t.toFixed(1) + "</text>";
    });
    opt.xt.forEach(function (t) {
      s += '<line x1="' + X(t) + '" x2="' + X(t) + '" y1="' + (m.t + ih) + '" y2="' + (m.t + ih + 4) + '" stroke="' + RULE + '"/>';
      s += '<text x="' + X(t) + '" y="' + (m.t + ih + 16) + '" text-anchor="middle">' + t.toFixed(1) + "</text>";
    });
    s += '<text class="lab" x="' + (m.l + iw / 2) + '" y="' + (H - 4) + '" text-anchor="middle">' + opt.xl + "</text>";
    s += '<text class="lab" transform="translate(11 ' + (m.t + ih / 2) + ') rotate(-90)" text-anchor="middle">' + opt.yl + "</text>";
    var order = opt.series.slice().sort(function (a, b) { return (a.hl ? 1 : 0) - (b.hl ? 1 : 0); });
    order.forEach(function (sr) {
      var pts = sr.points.filter(function (p) { return p[0] != null && p[1] != null; });
      if (!pts.length) return;
      var dpath = pts.map(function (p, i) { return (i ? "L" : "M") + X(p[0]).toFixed(1) + " " + Y(p[1]).toFixed(1); }).join("");
      s += '<path d="' + dpath + '" fill="none" stroke="' + (sr.hl ? ACCENT : GREY) + '" stroke-width="' + (sr.hl ? 2.2 : 1.2) + '"/>';
      if (sr.hl) pts.forEach(function (p) {
        var isDef = p[2];
        s += '<circle cx="' + X(p[0]).toFixed(1) + '" cy="' + Y(p[1]).toFixed(1) + '" r="' + (isDef ? 5 : 2.4) + '" fill="' +
          (isDef ? "#fff" : ACCENT) + '" stroke="' + ACCENT + '" stroke-width="1.5"><title>threshold ' + p[3].toFixed(2) +
          ": " + f2(p[1]) + "</title></circle>";
      });
    });
    box.innerHTML = s + "</svg>";
  }

  function curves(runs, SW, best) {
    var sel = document.getElementById("curve-run");
    runs.forEach(function (r) { sel.appendChild(el("option", { value: r.key }, r.label)); });
    sel.value = best;
    function draw() {
      var k = sel.value;
      function series(fx, fy) {
        return runs.map(function (r) {
          return { hl: r.key === k, points: SW[r.key].map(function (p) {
            return [fx(p), fy(p), Math.abs(p.threshold - r.threshold) < 1e-9, p.threshold];
          }) };
        });
      }
      var tt = [0.2, 0.4, 0.6, 0.8, 1.0], yt = [0, 0.2, 0.4, 0.6, 0.8, 1.0];
      svgChart(document.getElementById("c-recall"), { x: [0.15, 1], y: [0, 1], xt: tt, yt: yt, xl: "Threshold", yl: "Recall",
        aria: "Recall against threshold", series: series(function (p) { return p.threshold; }, function (p) { return p.recall; }) });
      svgChart(document.getElementById("c-precision"), { x: [0.15, 1], y: [0, 1], xt: tt, yt: yt, xl: "Threshold", yl: "Precision",
        aria: "Precision against threshold", series: series(function (p) { return p.threshold; }, function (p) { return p.precision; }) });
      svgChart(document.getElementById("c-pr"), { x: [0, 1], y: [0, 1], xt: [0, 0.2, 0.4, 0.6, 0.8, 1.0], yt: yt, xl: "Recall", yl: "Precision",
        aria: "Precision against recall", series: series(function (p) { return p.recall; }, function (p) { return p.precision; }) });
    }
    sel.addEventListener("change", draw);
    draw();
    var cap = document.querySelector("#c-pr").parentNode;
    cap.appendChild(el("p", { "class": "note" }, "Highlighted model in orange, the other five in grey. The open circle is the default threshold."));
  }

  // ------------------------------------------------------------------ map
  function map(CELLS, runs, best) {
    if (typeof L === "undefined") {
      document.getElementById("map").innerHTML = '<p class="note" style="padding:16px">The map library could not be loaded.</p>';
      return;
    }
    var LAYERS = [
      { k: "pv", t: "Census installations", run: false },
      { k: 0, t: "Found", run: true },
      { k: 1, t: "Missed", run: true },
      { k: 2, t: "False alarms", run: true },
      { k: 3, t: "All detections", run: true }
    ];
    var state = { run: best, layer: 0 };
    var m = L.map("map", { scrollWheelZoom: false, zoomSnap: 0.5 });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    }).addTo(m);

    function val(p) {
      var Ly = LAYERS[state.layer];
      return Ly.run ? p[state.run][Ly.k] : p.pv;
    }
    function fill(n) {
      if (!n) return { fillOpacity: 0 };
      return { fillColor: n >= 3 ? "#7c2d12" : ACCENT, fillOpacity: n === 1 ? 0.35 : n === 2 ? 0.65 : 0.85 };
    }
    var layer = L.geoJSON(CELLS, {
      style: function (f) {
        var s = fill(val(f.properties));
        s.color = "#8a867c"; s.weight = 0.4; s.opacity = 0.5;
        return s;
      },
      onEachFeature: function (f, lyr) {
        lyr.on("click", function (e) {
          var p = f.properties, r = runs.filter(function (x) { return x.key === state.run; })[0], c = p[state.run];
          L.popup().setLatLng(e.latlng).setContent(
            "<strong>One 40 m cell</strong><br>Census installations: " + p.pv +
            "<br><br>" + r.label + "<br>Found " + c[0] + ", missed " + c[1] + "<br>False alarms " + c[2] + ", detections " + c[3]
          ).openOn(m);
        });
      }
    }).addTo(m);
    m.fitBounds(layer.getBounds(), { padding: [6, 6] });

    var sel = document.getElementById("map-run");
    runs.forEach(function (r) { sel.appendChild(el("option", { value: r.key }, r.label)); });
    sel.value = best;
    var seg = document.getElementById("map-layer");
    LAYERS.forEach(function (Ly, i) {
      var b = el("button", { type: "button", role: "radio", "aria-checked": i === state.layer ? "true" : "false" }, Ly.t);
      b.addEventListener("click", function () { state.layer = i; redraw(); });
      seg.appendChild(b);
    });
    sel.addEventListener("change", function () { state.run = sel.value; redraw(); });

    function redraw() {
      layer.setStyle(function (f) {
        var s = fill(val(f.properties));
        s.color = "#8a867c"; s.weight = 0.4; s.opacity = 0.5;
        return s;
      });
      seg.querySelectorAll("button").forEach(function (b, i) { b.setAttribute("aria-checked", i === state.layer ? "true" : "false"); });
      sel.disabled = !LAYERS[state.layer].run;
      var tot = [0, 0, 0, 0], pv = 0, cellsWith = 0;
      CELLS.features.forEach(function (f) {
        var p = f.properties; pv += p.pv;
        for (var i = 0; i < 4; i++) tot[i] += p[state.run][i];
        if (val(p) > 0) cellsWith++;
      });
      var r = runs.filter(function (x) { return x.key === state.run; })[0];
      document.getElementById("map-total").textContent = LAYERS[state.layer].run
        ? r.label + " at threshold " + r.threshold + ": found " + tot[0] + ", missed " + tot[1] + ", false alarms " + tot[2] +
          ", detections " + tot[3] + ". Shaded cells: " + cellsWith + "."
        : "Census: " + pv + " installations in " + cellsWith + " of " + CELLS.features.length + " cells.";
    }
    var lg = document.getElementById("map-legend");
    lg.innerHTML = '<span class="item"><span class="sw" style="background:transparent"></span> 0</span>' +
      '<span class="item"><span class="sw" style="background:' + ACCENT + ';opacity:.35"></span> 1</span>' +
      '<span class="item"><span class="sw" style="background:' + ACCENT + ';opacity:.65"></span> 2</span>' +
      '<span class="item"><span class="sw" style="background:#7c2d12;opacity:.85"></span> 3 or more</span>' +
      '<span class="item">per cell. Tap a cell for its counts.</span>';
    redraw();
  }

  // ------------------------------------------------------------------ gallery
  function gallery(S) {
    if (!S.show_gallery) { document.getElementById("gallery-pending").hidden = false; return; }
    getJSON("data/gallery.json").then(function (G) {
      var body = document.getElementById("gallery-body");
      var parts = {
        fp: "Detections that were not solar panels",
        census_miss: "Detections that were real installations the census missed",
        wh: "Solar water heaters",
        arrays: "Census installations, found or missed by " + G.run_label + ", the model with the highest recall"
      };
      var seen = {};
      G.groups.forEach(function (g) {
        if (!g.shown) return;
        if (!seen[g.section]) { body.appendChild(el("p", { "class": "g-part" }, parts[g.section])); seen[g.section] = 1; }
        var box = el("div", { "class": "g-group" });
        box.appendChild(el("h3", { "class": g.key.indexOf("water_heater") === 0 ? "wh" : "" }, g.title));
        var count;
        if (g.section === "wh") {
          count = g.total + " water heaters in the census; " + (g.ignored === g.total ? "none" : (g.total - g.ignored)) +
            " detected by any model at its default threshold. " + g.shown + " shown.";
        } else if (g.section === "arrays") {
          count = g.total + " in this group; " + g.shown + " shown.";
        } else {
          count = g.total + " of the checked detections; " + g.shown + " shown.";
        }
        box.appendChild(el("p", { "class": "count" }, count));
        var grid = el("div", { "class": "grid" });
        g.items.forEach(function (it) {
          var fig = el("figure");
          fig.appendChild(el("img", { src: it.src, alt: it.alt, loading: "lazy", width: 400, height: 400 }));
          fig.appendChild(el("figcaption", null, it.caption));
          grid.appendChild(fig);
        });
        box.appendChild(grid);
        body.appendChild(box);
      });
      document.getElementById("gallery-credit").textContent = G.credit;
      document.getElementById("gallery").hidden = false;
    }).catch(function (e) { console.error(e); });
  }
})();
