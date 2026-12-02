// Talsperren und Wasser: Niederschlag der letzten 12 Monate am Brocken im Vergleich zum Mittel
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const MON = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"];
  const MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
  const zahl = (v) => (v == null ? "–" : String(Math.round(v)));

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
    const leg = document.createElement("ul");
    leg.className = "dm-legende";
    leg.innerHTML = `<li><i class="balken"></i>gemessen</li><li><i class="strich"></i>Mittel ${d.normal_zeitraum[0]}–${d.normal_zeitraum[1]}</li>`;
    box.appendChild(leg);
    const daten = d.monate;
    const W = Math.max(320, box.clientWidth || 720), H = Math.round(Math.min(280, Math.max(200, W * 0.36))), m = { l: 40, r: 10, t: 12, b: 26 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const max = Math.max(...daten.map((x) => Math.max(x.rr || 0, x.normal || 0)));
    const ymax = Math.ceil(max / 50) * 50;
    const Y = (v) => m.t + ih - (v / ymax) * ih;
    const schritt = iw / daten.length, bw = Math.max(6, schritt * 0.62);
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Niederschlag je Monat auf dem ${d.station.name}, letzte 12 Monate, mit Mittelwert` }, box);
    const tick = ymax > 200 ? 100 : 50;
    for (let v = 0; v <= ymax; v += tick) {
      el("line", { x1: m.l, x2: m.l + iw, y1: Y(v), y2: Y(v), stroke: v ? "var(--dm-grid)" : "var(--dm-axis)", "stroke-width": 1 }, svg);
      el("text", { x: m.l - 6, y: Y(v) + 4, "text-anchor": "end" }, svg).textContent = v + (v + tick > ymax ? " mm" : "");
    }
    const tip = tooltip(box);
    daten.forEach((x, i) => {
      const x0 = m.l + i * schritt, bx = x0 + (schritt - bw) / 2;
      if (x.rr != null && x.rr > 0) {
        const y = Y(x.rr), r = Math.min(4, bw / 2, ih - (y - m.t));
        el("path", { d: `M${bx},${m.t + ih}V${y + r}Q${bx},${y} ${bx + r},${y}H${bx + bw - r}Q${bx + bw},${y} ${bx + bw},${y + r}V${m.t + ih}Z`, fill: "var(--ws-rr)" }, svg);
      }
      if (x.normal != null) {
        el("line", { x1: bx - 3, x2: bx + bw + 3, y1: Y(x.normal), y2: Y(x.normal), stroke: "var(--card)", "stroke-width": 5, "stroke-linecap": "round" }, svg);
        el("line", { x1: bx - 3, x2: bx + bw + 3, y1: Y(x.normal), y2: Y(x.normal), stroke: "var(--ws-normal)", "stroke-width": 2, "stroke-linecap": "round" }, svg);
      }
      if (W >= 480 || i % 2 === 0) {
        el("text", { x: x0 + schritt / 2, y: H - 8, "text-anchor": "middle" }, svg).textContent =
          MON[x.monat - 1] + (x.monat === 1 || i === 0 ? " " + String(x.jahr).slice(2) : "");
      }
      const hit = el("rect", { x: x0, y: m.t, width: schritt, height: ih, fill: "transparent" }, svg);
      const zeigen = () => {
        const b = svg.getBoundingClientRect();
        const p = x.rr != null && x.normal ? Math.round((100 * x.rr) / x.normal) + " % des Mittels" : "";
        tip.show(`<b>${MONATE[x.monat - 1]} ${x.jahr}</b><span class="sw" style="background:var(--ws-rr)"></span>gemessen: ${x.rr == null ? "unvollständig" : zahl(x.rr) + " mm"}<br>Mittel: ${zahl(x.normal)} mm${p ? "<br>" + p : ""}`,
          ((x0 + schritt / 2) / W) * b.width, (Y(Math.max(x.rr || 0, x.normal || 0)) / H) * b.height);
      };
      hit.addEventListener("pointerenter", zeigen);
      hit.addEventListener("pointerdown", zeigen);
      hit.addEventListener("pointerleave", tip.hide);
    });
  }

  async function start() {
    const box = document.getElementById("ws-chart");
    if (!box) return;
    let d;
    try { d = await (await fetch("/wasser/data.json")).json(); } catch (err) {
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
