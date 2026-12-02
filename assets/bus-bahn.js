// Bus und Bahn: Haltestellen auf der Karte, eingefärbt nach Abfahrten am gewählten Tag
(function () {
  "use strict";
  const TAGE = ["Werktag", "Samstag", "Sonntag"];
  const norm = (s) => s.toLowerCase().normalize("NFKD").replace(/[̀-ͯ]/g, "").replace(/ß/g, "ss");

  function start() {
    const box = document.getElementById("bb-karte-box"), roh = document.getElementById("bb-daten");
    if (!box || !roh || typeof L === "undefined") return;
    const d = JSON.parse(roh.textContent);
    const klasse = (w) => d.klassen.findIndex(([a, b]) => w >= a && w <= b);
    const map = L.map(box, { scrollWheelZoom: false, preferCanvas: true });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a> · Fahrplan: gtfs.de/DELFI, CC BY 4.0',
    }).addTo(map);
    map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
    map.on("click focus", () => map.scrollWheelZoom.enable());
    const layer = L.layerGroup().addTo(map);
    const punkte = d.punkte.map(([lat, lon, name, w, sa, so, erste, letzte]) => {
      const m = L.circleMarker([lat, lon], { radius: 5, color: "#ffffff", weight: 1, fillOpacity: 0.95 });
      const div = document.createElement("div");
      const b = document.createElement("strong");
      b.textContent = name;
      div.append(b);
      [["Werktag", w], ["Samstag", sa], ["Sonntag", so]].forEach(([t, n]) => {
        div.append(document.createElement("br"), document.createTextNode(`${t}: ${n} Abfahrten`));
      });
      if (erste) div.append(document.createElement("br"), document.createTextNode(`werktags ${erste} bis ${letzte} Uhr`));
      m.bindPopup(div);
      return { m, name: norm(name), abf: [w, sa, so], lat, lon };
    });
    map.fitBounds(L.latLngBounds(punkte.map((p) => [p.lat, p.lon])), { padding: [16, 16] });

    function zeigen(zoomen) {
      const tag = Number(document.getElementById("bb-tag").value);
      const q = norm(document.getElementById("bb-q").value.trim());
      layer.clearLayers();
      // erst die schwach bedienten, dann die stark bedienten zeichnen, damit diese oben liegen
      const sel = punkte.filter((p) => !q || p.name.includes(q)).sort((a, b) => a.abf[tag] - b.abf[tag]);
      sel.forEach((p) => {
        const k = klasse(p.abf[tag]);
        const f = box.clientWidth < 500 ? 0.6 : 1;
        p.m.setStyle({ fillColor: d.klassen[k][2], radius: (k === 0 ? 3 : 3.5 + k) * f });
        p.m.addTo(layer);
      });
      if (zoomen && q && sel.length) map.fitBounds(L.latLngBounds(sel.map((p) => [p.lat, p.lon])), { padding: [24, 24], maxZoom: 15 });
      box.setAttribute("aria-label", `Karte der Haltestellen nach Zahl der Abfahrten am ${TAGE[tag]}`);
    }
    document.getElementById("bb-tag").addEventListener("change", () => zeigen(false));
    document.getElementById("bb-q").addEventListener("input", () => zeigen(true));
    document.getElementById("bb-filter").addEventListener("submit", (ev) => ev.preventDefault());
    zeigen(false);
  }
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", start) : start();
})();
