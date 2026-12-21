/* Burgen, Schlösser und Ruinen: Karte und Gruppenfilter. Liste und Filterknöpfe stehen schon im HTML,
   die Daten kommen aus /burgen/daten.json (beides erzeugt von scripts/burgen/build.py). */
(() => {
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const TYP = {n: 'node', w: 'way', r: 'relation'};
  const css = getComputedStyle(document.documentElement);
  const farbe = g => css.getPropertyValue('--bg-' + g).trim() || '#1f4d3a';
  const ruhig = matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';

  const filter = $('bg-filter');
  const knoepfe = [...filter.querySelectorAll('button[data-g]')];
  const eintraege = [...document.querySelectorAll('.bg-eintrag')];
  const aktiv = new Set(knoepfe.map(b => b.dataset.g));
  let D = null, gruppeName = {};

  const karte = L.map('bg-karte', {preferCanvas: true, scrollWheelZoom: false});
  karte.on('click focus', () => karte.scrollWheelZoom.enable());
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 19,
    attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a>'}).addTo(karte);
  const cluster = L.markerClusterGroup({maxClusterRadius: 40, showCoverageOnHover: false});
  karte.addLayer(cluster);

  const popup = (o, i) => {
    const zeilen = [['Art', esc(gruppeName[o.g])], ['Gemeinde', esc(D.gemeinden[o.k])]];
    if (o.j) zeilen.push(['Entstanden', esc(o.j) + ' (laut Wikidata)']);
    if (o.g === 'burgstall') zeilen.push(['Lage', 'ungefähr']);
    const links = [];
    if (o.wp) links.push(`<a href="${esc(o.wp)}">Wikipedia</a>`);
    if (o.o) links.push(`<a href="https://www.openstreetmap.org/${TYP[o.o[0]]}/${esc(o.o.slice(1))}">OpenStreetMap</a>`);
    if (o.q) links.push(`<a href="https://www.wikidata.org/wiki/${esc(o.q)}">Wikidata</a>`);
    links.push(`<a href="#b-${i}">In der Liste</a>`);
    return `<div class="bg-pop"><h3>${esc(o.n)}</h3>
      <dl>${zeilen.map(([a, b]) => `<dt>${a}</dt><dd>${b}</dd>`).join('')}</dl>
      <p class="bg-poplinks">${links.join('')}</p></div>`;
  };

  // Liste und Karte nach den gedrückten Knöpfen zeigen
  const zeichnen = () => {
    eintraege.forEach(li => { li.hidden = !aktiv.has(li.dataset.g); });
    document.querySelectorAll('.bg-gemeinde').forEach(s => {
      s.hidden = !s.querySelector('.bg-eintrag:not([hidden])');
    });
    const n = eintraege.filter(li => !li.hidden).length;
    $('bg-anzahl').textContent = n === eintraege.length ? `${n} Orte` : `${n} von ${eintraege.length} Orten`;
    if (!D) return;
    cluster.clearLayers();
    cluster.addLayers(D.objekte.filter(o => aktiv.has(o.g)).map(o => o._m));
  };

  knoepfe.forEach(b => b.addEventListener('click', () => {
    const an = b.getAttribute('aria-pressed') !== 'true';
    b.setAttribute('aria-pressed', an ? 'true' : 'false');
    if (an) aktiv.add(b.dataset.g); else aktiv.delete(b.dataset.g);
    zeichnen();
  }));

  filter.hidden = false;  // erst jetzt, wenn Karte und Klick-Handler stehen

  fetch('/burgen/daten.json').then(r => r.json()).then(d => {
    D = d;
    gruppeName = Object.fromEntries(D.gruppen);
    D.objekte.forEach((o, i) => {
      const verschwunden = o.g === 'burgstall';  // Lage ungefähr: gestrichelter Rand, blasse Füllung
      o._m = L.circleMarker([o.y, o.x], {radius: 7, color: verschwunden ? farbe(o.g) : '#fff', weight: 2,
        dashArray: verschwunden ? '3 3' : null, fillColor: farbe(o.g), fillOpacity: verschwunden ? .35 : .95})
        .bindPopup(() => popup(o, i), {minWidth: 220, maxWidth: 300});
    });
    // Je Eintrag ein Knopf, der den Ort auf der Karte zeigt
    eintraege.forEach(li => {
      const i = +li.dataset.i, o = D.objekte[i];
      if (!o) return;
      const p = li.querySelector('.bg-links');
      const knopf = document.createElement('button');
      knopf.type = 'button';
      knopf.textContent = 'Auf der Karte';
      knopf.addEventListener('click', () => {
        $('bg-karte').scrollIntoView({behavior: ruhig, block: 'center'});
        cluster.zoomToShowLayer(o._m, () => o._m.openPopup());
      });
      if (p.childNodes.length) p.append(' · ');
      p.append(knopf);
    });
    karte.fitBounds(L.latLngBounds(D.objekte.map(o => [o.y, o.x])).pad(0.05));
    zeichnen();
  }).catch(() => { $('bg-anzahl').textContent = 'Die Kartendaten konnten nicht geladen werden. Die Liste unten bleibt nutzbar.'; });

  zeichnen();
})();
