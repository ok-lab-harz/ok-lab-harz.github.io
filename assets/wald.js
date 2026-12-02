// Wald im Harz: Baumverlust je Jahr als Balken
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const zahl = (v) => (v == null ? "–" : Math.round(v).toLocaleString("de-DE"));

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

  function chart(box, d) {
    box.textContent = "";
    const r = d.jahre;
    const W = Math.max(320, box.clientWidth || 720), H = Math.round(Math.min(300, Math.max(210, W * 0.38))), m = { l: 52, r: 10, t: 18, b: 26 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const max = Math.max(...r.map((x) => x.ha));
    const tick = max > 6000 ? 2000 : max > 3000 ? 1000 : 500;
    const ymax = Math.ceil(max / tick) * tick;
    const Y = (v) => m.t + ih - (v / ymax) * ih;
    const schritt = iw / r.length, bw = Math.max(4, schritt - (schritt > 10 ? 3 : 1.5));
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Baumverlust je Jahr im ${d.kreis}, ${r[0].jahr} bis ${r[r.length - 1].jahr}, in Hektar` }, box);
    for (let v = 0; v <= ymax; v += tick) {
      el("line", { x1: m.l, x2: m.l + iw, y1: Y(v), y2: Y(v), stroke: v ? "var(--dm-grid)" : "var(--dm-axis)", "stroke-width": 1 }, svg);
      el("text", { x: m.l - 6, y: Y(v) + 4, "text-anchor": "end" }, svg).textContent = zahl(v) + (v + tick > ymax ? " ha" : "");
    }
    const spitze = r.reduce((a, b) => (b.ha > a.ha ? b : a));
    const tip = tooltip(box);
    r.forEach((x, i) => {
      const x0 = m.l + i * schritt, bx = x0 + (schritt - bw) / 2;
      if (x.ha > 0) {
        const y = Y(x.ha), rr = Math.min(4, bw / 2, ih - (y - m.t));
        el("path", { d: `M${bx},${m.t + ih}V${y + rr}Q${bx},${y} ${bx + rr},${y}H${bx + bw - rr}Q${bx + bw},${y} ${bx + bw},${y + rr}V${m.t + ih}Z`, fill: "var(--wa-bar)" }, svg);
      }
      if (x === spitze) el("text", { x: x0 + schritt / 2, y: Y(x.ha) - 6, "text-anchor": "middle", class: "lbl" }, svg).textContent = zahl(x.ha) + " ha";
      if (x.jahr % (W < 520 ? 5 : 2) === 1 || x.jahr === r[0].jahr) {
        el("text", { x: x0 + schritt / 2, y: H - 8, "text-anchor": "middle" }, svg).textContent = W < 520 ? "’" + String(x.jahr).slice(2) : x.jahr;
      }
      const hit = el("rect", { x: x0, y: m.t, width: schritt, height: ih, fill: "transparent" }, svg);
      const zeigen = () => {
        const b = svg.getBoundingClientRect();
        tip.show(`<b>${x.jahr}</b>${zahl(x.ha)} ha Baumkronen verloren` + (x.feuer >= 1 ? `<br>davon durch Feuer: ${zahl(x.feuer)} ha` : ""),
          ((x0 + schritt / 2) / W) * b.width, (Y(x.ha) / H) * b.height);
      };
      hit.addEventListener("pointerenter", zeigen);
      hit.addEventListener("pointerdown", zeigen);
      hit.addEventListener("pointerleave", tip.hide);
    });
  }

  // Karte: Flächen mit Baumverlust als Bild über OpenStreetMap, dazu Gemeindegrenzen
  function karte() {
    const box = document.getElementById("wa-karte-box"), daten = document.getElementById("wa-karte-daten");
    if (!box || !daten || typeof L === "undefined") return;
    const k = JSON.parse(daten.textContent);
    const map = L.map(box, { scrollWheelZoom: false });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 16, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a> · Waldverlust: Hansen/UMD, CC BY 4.0',
    }).addTo(map);
    map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
    map.on("click focus", () => map.scrollWheelZoom.enable());
    const grenzen = [k.sw, k.no];
    L.imageOverlay(k.bild, grenzen, { opacity: 0.9, alt: "Flächen mit Baumverlust seit 2001" }).addTo(map);
    map.fitBounds(grenzen);
    fetch("/assets/gemeinden.geojson").then((r) => r.json()).then((g) => {
      L.geoJSON(g, {
        style: { color: "#52514e", weight: 1, fill: false, opacity: 0.7 },
        onEachFeature: (f, l) => l.bindTooltip(f.properties.name, { sticky: true }),
      }).addTo(map);
    }).catch(() => {});
  }

  async function start() {
    karte();
    const box = document.getElementById("wa-chart");
    if (!box) return;
    let d;
    try { d = await (await fetch("/wald/data.json")).json(); } catch (err) {
      box.textContent = "Die Grafik konnte nicht geladen werden. Die Werte stehen in der Tabelle darunter.";
      return;
    }
    chart(box, d);
    let breite = box.clientWidth, timer;
    window.addEventListener("resize", () => {
      clearTimeout(timer);
      timer = setTimeout(() => { if (box.clientWidth !== breite) { breite = box.clientWidth; chart(box, d); } }, 150);
    });
  }
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", start) : start();
})();
