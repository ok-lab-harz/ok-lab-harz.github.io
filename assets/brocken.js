// Klima am Brocken: Wärmestreifen, Jahresmitteltemperatur Gipfel und Vorland, Schneetage je Winter
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const zahl = (v, n = 1) => (v == null ? "–" : v.toFixed(n).replace(".", ",").replace("-", "−"));
  const vorz = (v) => (v == null ? "–" : (v > 0 ? "+" : "") + zahl(v));

  function el(tag, attrs, parent) {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }

  function tooltip(box) {
    const t = document.createElement("div");
    t.className = "dm-tip";
    t.hidden = true;
    box.appendChild(t);
    return {
      show(html, x, y) {
        t.innerHTML = html;
        t.hidden = false;
        const bw = box.clientWidth, tw = t.offsetWidth;
        t.style.left = Math.max(0, Math.min(bw - tw, x + 14)) + "px";
        t.style.top = Math.max(0, y - t.offsetHeight - 10) + "px";
      },
      hide() { t.hidden = true; },
    };
  }

  // Stufe für die Abweichung: halbe Grad, je Arm vier Stufen
  function stufe(a) {
    const s = Math.min(4, Math.floor((Math.abs(a) + 0.25) / 0.5));
    return a < 0 ? -s : s;
  }

  function streifen(box, g, ref) {
    box.textContent = "";
    const jahre = g.jahre;
    const von = jahre[0].jahr, bis = jahre[jahre.length - 1].jahr, n = bis - von + 1;
    const nachJahr = new Map(jahre.map((j) => [j.jahr, j]));
    const W = Math.max(320, box.clientWidth || 720), H = Math.round(Math.min(200, Math.max(120, W * 0.22))), m = { t: 0, b: 22 };
    const sw = W / n;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": `Wärmestreifen Brocken ${von} bis ${bis}: Abweichung der Jahresmitteltemperatur vom Mittel ${ref[0]} bis ${ref[1]}` }, box);
    const tip = tooltip(box);
    for (let k = 0; k < n; k++) {
      const jahr = von + k, j = nachJahr.get(jahr), a = j && j.abw;
      const r = el("rect", { x: (k * sw).toFixed(2), y: m.t, width: (sw + 0.6).toFixed(2), height: H - m.t - m.b }, svg);
      if (a == null) r.setAttribute("class", "leer");
      else r.setAttribute("fill", `var(--kl-d${stufe(a)})`);
      if (jahr % (W < 520 ? 25 : 10) === 0) {
        el("line", { x1: (k + 0.5) * sw, x2: (k + 0.5) * sw, y1: H - m.b, y2: H - m.b + 4, stroke: "var(--dm-axis)" }, svg);
        el("text", { x: (k + 0.5) * sw, y: H - 6, "text-anchor": "middle" }, svg).textContent = jahr;
      }
      const zeigen = () => {
        const b = svg.getBoundingClientRect();
        tip.show(a == null ? `<b>${jahr}</b>keine vollständigen Messwerte`
          : `<b>${jahr}</b>${zahl(j.tm)} °C im Jahresmittel<br>${vorz(a)} Grad gegenüber ${ref[0]}–${ref[1]}`,
          ((k + 0.5) * sw / W) * b.width, ((H - m.b) * 0.35 / H) * b.height);
      };
      r.addEventListener("pointerenter", zeigen);
      r.addEventListener("pointerdown", zeigen);
      r.addEventListener("pointerleave", tip.hide);
    }
    // Farbskala als Legende
    const skala = document.createElement("div");
    skala.className = "kl-skala";
    skala.setAttribute("aria-hidden", "true");
    let html = '<span class="g"><span class="t">kälter</span>';
    for (let s = -4; s <= 4; s++) html += `<span class="f" style="background:var(--kl-d${s})" title="${s === 0 ? "±0,25" : vorz(s * 0.5)} Grad"></span>`;
    skala.innerHTML = html + '<span class="t">wärmer</span></span><span class="t">je Stufe ein halbes Grad</span>';
    box.appendChild(skala);
  }

  function gleitend(werte, fenster) {
    const h = Math.floor(fenster / 2);
    return werte.map((_, i) => {
      if (i < h || i > werte.length - 1 - h) return null;
      const t = werte.slice(i - h, i + h + 1).filter((v) => v != null);
      return t.length >= fenster - 2 ? t.reduce((a, b) => a + b, 0) / t.length : null;
    });
  }

  function verlauf(box, g, v) {
    box.textContent = "";
    const leg = document.createElement("ul");
    leg.className = "dm-legende";
    leg.innerHTML = `<li><i style="border-color:var(--kl-gipfel)"></i>${g.name} (${g.hoehe} m)</li>` +
      `<li><i style="border-color:var(--kl-vorland)"></i>${v.name} (${v.hoehe} m)</li>`;
    box.appendChild(leg);

    const von = g.jahre[0].jahr, bis = g.jahre[g.jahre.length - 1].jahr, n = bis - von + 1;
    const reihe = (s) => { const mp = new Map(s.jahre.map((j) => [j.jahr, j.tm])); return Array.from({ length: n }, (_, k) => mp.has(von + k) ? mp.get(von + k) : null); };
    const serien = [
      { name: g.name, farbe: "var(--kl-gipfel)", werte: reihe(g) },
      { name: v.name, farbe: "var(--kl-vorland)", werte: reihe(v) },
    ];
    serien.forEach((s) => { s.mittel = gleitend(s.werte, 11); });

    const W = Math.max(320, box.clientWidth || 720), H = Math.round(Math.min(320, Math.max(230, W * 0.42))), m = { l: 34, r: W < 520 ? 14 : 92, t: 12, b: 26 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const alle = serien.flatMap((s) => s.werte).filter((x) => x != null);
    const ymin = Math.floor(Math.min(...alle)) - 1, ymax = Math.ceil(Math.max(...alle)) + 1;
    const X = (k) => m.l + (k / (n - 1)) * iw;
    const Y = (t) => m.t + ih - ((t - ymin) / (ymax - ymin)) * ih;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": `Jahresmitteltemperatur ${g.name} und ${v.name} von ${von} bis ${bis}` }, box);
    const schritt = ymax - ymin > 10 ? 2 : 1;
    for (let t = Math.ceil(ymin / schritt) * schritt; t <= ymax; t += schritt) {
      el("line", { x1: m.l, x2: m.l + iw, y1: Y(t), y2: Y(t), stroke: "var(--dm-grid)", "stroke-width": 1 }, svg);
      el("text", { x: m.l - 6, y: Y(t) + 4, "text-anchor": "end" }, svg).textContent = t + (t + schritt > ymax ? " °C" : "");
    }
    el("line", { x1: m.l, x2: m.l + iw, y1: m.t + ih, y2: m.t + ih, stroke: "var(--dm-axis)" }, svg);
    for (let k = 0; k < n; k++) {
      const jahr = von + k;
      if (jahr % (W < 520 ? 25 : 10) === 0) {
        el("line", { x1: X(k), x2: X(k), y1: m.t + ih, y2: m.t + ih + 4, stroke: "var(--dm-axis)" }, svg);
        el("text", { x: X(k), y: H - 8, "text-anchor": "middle" }, svg).textContent = jahr;
      }
    }
    const pfad = (werte) => {
      let d = "", an = false;
      werte.forEach((t, k) => {
        if (t == null) { an = false; return; }
        d += `${an ? "L" : "M"}${X(k).toFixed(1)},${Y(t).toFixed(1)}`;
        an = true;
      });
      return d;
    };
    const enden = [];
    serien.forEach((s) => {
      el("path", { d: pfad(s.werte), fill: "none", stroke: s.farbe, "stroke-width": 1, "stroke-opacity": 0.45, "stroke-linejoin": "round" }, svg);
      el("path", { d: pfad(s.mittel), fill: "none", stroke: s.farbe, "stroke-width": 2.5, "stroke-linejoin": "round", "stroke-linecap": "round" }, svg);
      const k = s.mittel.length - 1 - [...s.mittel].reverse().findIndex((x) => x != null);
      if (k < s.mittel.length) enden.push({ s, y: Y(s.mittel[k]) });
    });
    if (W >= 520) {
      enden.sort((a, b) => a.y - b.y);
      for (let i = 1; i < enden.length; i++) if (enden[i].y - enden[i - 1].y < 14) enden[i].y = enden[i - 1].y + 14;
      enden.forEach((e) => { el("text", { x: m.l + iw + 8, y: e.y + 4, class: "lbl" }, svg).textContent = e.s.name; });
    }

    const kreuz = el("line", { y1: m.t, y2: m.t + ih, stroke: "var(--dm-axis)", "stroke-width": 1, visibility: "hidden" }, svg);
    const punkte = serien.map((s) => el("circle", { r: 4.5, fill: s.farbe, stroke: "var(--card)", "stroke-width": 2, visibility: "hidden" }, svg));
    const flaeche = el("rect", { x: m.l, y: m.t, width: iw, height: ih, fill: "transparent" }, svg);
    const tip = tooltip(box);
    function zeigen(ev) {
      const r = svg.getBoundingClientRect();
      const px = ((ev.clientX - r.left) / r.width) * W;
      const k = Math.max(0, Math.min(n - 1, Math.round(((px - m.l) / iw) * (n - 1))));
      kreuz.setAttribute("x1", X(k)); kreuz.setAttribute("x2", X(k)); kreuz.setAttribute("visibility", "visible");
      serien.forEach((s, i) => {
        const t = s.werte[k];
        punkte[i].setAttribute("visibility", t == null ? "hidden" : "visible");
        if (t != null) { punkte[i].setAttribute("cx", X(k)); punkte[i].setAttribute("cy", Y(t)); }
      });
      const oben = Math.min(...serien.map((s) => s.werte[k] == null ? m.t + ih / 2 : Y(s.werte[k])));
      tip.show(`<b>${von + k}</b>` + serien.map((s) =>
        `<span class="sw" style="background:${s.farbe}"></span>${s.name}: ${s.werte[k] == null ? "keine Daten" : zahl(s.werte[k]) + " °C"}` +
        (s.mittel[k] != null ? ` <span style="color:var(--muted)">(11-Jahres-Mittel ${zahl(s.mittel[k])})</span>` : "")).join("<br>"),
        (X(k) / W) * r.width, (oben / H) * r.height);
    }
    flaeche.addEventListener("pointermove", zeigen);
    flaeche.addEventListener("pointerdown", zeigen);
    flaeche.addEventListener("pointerleave", () => {
      tip.hide(); kreuz.setAttribute("visibility", "hidden"); punkte.forEach((p) => p.setAttribute("visibility", "hidden"));
    });
  }

  function schnee(box, g) {
    box.textContent = "";
    const w = g.winter;
    const von = w[0].winter, bis = w[w.length - 1].winter, n = bis - von + 1;
    const nach = new Map(w.map((x) => [x.winter, x]));
    const W = Math.max(320, box.clientWidth || 720), H = Math.round(Math.min(260, Math.max(190, W * 0.34))), m = { l: 34, r: 10, t: 12, b: 26 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const ymax = Math.ceil(Math.max(...w.map((x) => x.schneetage)) / 50) * 50;
    const Y = (v) => m.t + ih - (v / ymax) * ih;
    const schritt = iw / n, bw = Math.max(1.5, schritt - (schritt > 5 ? 2 : 0.6));
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Tage mit Schneedecke je Winter auf dem ${g.name}, ${von} bis ${bis}` }, box);
    for (let v = 0; v <= ymax; v += 50) {
      el("line", { x1: m.l, x2: m.l + iw, y1: Y(v), y2: Y(v), stroke: v ? "var(--dm-grid)" : "var(--dm-axis)", "stroke-width": 1 }, svg);
      el("text", { x: m.l - 6, y: Y(v) + 4, "text-anchor": "end" }, svg).textContent = v;
    }
    const tip = tooltip(box);
    for (let k = 0; k < n; k++) {
      const jahr = von + k, x0 = m.l + k * schritt, x = x0 + (schritt - bw) / 2, d = nach.get(jahr);
      if (d && d.schneetage > 0) {
        const y = Y(d.schneetage), r = Math.min(4, bw / 2, ih - (y - m.t));
        el("path", { d: `M${x},${m.t + ih}V${y + r}Q${x},${y} ${x + r},${y}H${x + bw - r}Q${x + bw},${y} ${x + bw},${y + r}V${m.t + ih}Z`,
          fill: "var(--kl-gipfel)" }, svg);
      }
      if (jahr % (W < 520 ? 25 : 10) === 0) {
        el("text", { x: x0 + schritt / 2, y: H - 8, "text-anchor": "middle" }, svg).textContent = jahr;
      }
      const hit = el("rect", { x: x0, y: m.t, width: schritt, height: ih, fill: "transparent" }, svg);
      const zeigen = () => {
        const b = svg.getBoundingClientRect();
        tip.show(d ? `<b>Winter ${jahr - 1}/${String(jahr).slice(2)}</b>${d.schneetage} Tage mit Schneedecke<br>höchste Schneedecke ${d.max} cm`
          : `<b>Winter ${jahr - 1}/${String(jahr).slice(2)}</b>keine vollständige Schneemessung`,
          ((x0 + schritt / 2) / W) * b.width, ((d ? Y(d.schneetage) : m.t + ih / 2) / H) * b.height);
      };
      hit.addEventListener("pointerenter", zeigen);
      hit.addEventListener("pointerdown", zeigen);
      hit.addEventListener("pointerleave", tip.hide);
    }
  }

  async function start() {
    const boxS = document.getElementById("kl-chart-streifen");
    if (!boxS) return;
    const boxV = document.getElementById("kl-chart-verlauf"), boxN = document.getElementById("kl-chart-schnee");
    let daten;
    try {
      daten = await (await fetch("/brocken/data.json")).json();
    } catch (err) {
      boxS.textContent = "Die Grafiken konnten nicht geladen werden. Die Werte stehen in der Tabelle unten.";
      return;
    }
    const zeichnen = () => {
      streifen(boxS, daten.gipfel, daten.referenz);
      verlauf(boxV, daten.gipfel, daten.vorland);
      schnee(boxN, daten.gipfel);
    };
    zeichnen();
    let breite = boxS.clientWidth, timer;
    window.addEventListener("resize", () => {
      clearTimeout(timer);
      timer = setTimeout(() => { if (boxS.clientWidth !== breite) { breite = boxS.clientWidth; zeichnen(); } }, 150);
    });
  }
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", start) : start();
})();
