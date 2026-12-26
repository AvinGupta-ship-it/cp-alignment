# Texas data center census atlas

The map shows the geocoded facilities of the released census (version 1). Each point is a
facility assembled from one or more public records; colors give the record systems that hold it.
The census is a documented partial inventory: its recall on a company-published known population
is 0.85, and facilities that appear in no public system are absent. Points are entity-level
records, not descriptions of any facility's operation or permits.

<div id="atlas-controls" style="margin:0.5rem 0;font-size:0.8rem"></div>
<div id="atlas" style="height:560px;border:1px solid #ccc"></div>
<p id="atlas-count" style="font-size:0.75rem"></p>

Sources: Texas Department of Licensing and Regulation (TABS project registrations), TCEQ point
source emissions inventory, EPA ICIS-Air, TCEQ federal operating permits; geocoding by the U.S.
Census Bureau geocoder. Basemap © OpenStreetMap contributors. Data:
[census.geojson](assets/census.geojson).

<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script>
(function () {
  const COLORS = {tabs: "#0072B2", tceq_psei: "#D55E00", icis_air: "#009E73", tceq_title_v: "#CC79A7"};
  const LABELS = {tabs: "Building registrations", tceq_psei: "Emissions inventory",
                  icis_air: "ICIS-Air", tceq_title_v: "Title V permits"};
  const map = L.map("atlas").setView([31.0, -99.0], 6);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {maxZoom: 18,
    attribution: "&copy; OpenStreetMap contributors"}).addTo(map);
  const layer = L.layerGroup().addTo(map);
  const active = new Set(Object.keys(COLORS));
  let features = [];
  const controls = document.getElementById("atlas-controls");
  Object.entries(LABELS).forEach(([key, label]) => {
    const id = "src-" + key;
    controls.insertAdjacentHTML("beforeend",
      `<label style="margin-right:1rem"><input type="checkbox" id="${id}" checked> ` +
      `<span style="color:${COLORS[key]}">&#9679;</span> ${label}</label>`);
  });
  controls.insertAdjacentHTML("beforeend",
    '<label><input type="checkbox" id="known"> Known population only</label>');
  function color(sources) {
    const s = sources.split("+");
    for (const k of ["tceq_title_v", "tceq_psei", "icis_air", "tabs"]) if (s.includes(k)) return COLORS[k];
    return "#777";
  }
  function draw() {
    layer.clearLayers();
    const knownOnly = document.getElementById("known").checked;
    let n = 0;
    features.forEach(f => {
      const p = f.properties;
      if (!p.sources.split("+").some(s => active.has(s))) return;
      if (knownOnly && !p.known_population) return;
      const [lon, lat] = f.geometry.coordinates;
      L.circleMarker([lat, lon], {radius: 5, color: "#fff", weight: 1, fillColor: color(p.sources),
        fillOpacity: 0.9})
        .bindPopup(`<b>${p.name}</b><br>${p.id}<br>Sources: ${p.sources.replaceAll("+", ", ")}` +
                   `<br>Records: ${p.records}<br>County FIPS: ${p.county_fips}` +
                   (p.ozone_area ? `<br>Ozone area: ${p.ozone_area}` : ""))
        .addTo(layer);
      n += 1;
    });
    document.getElementById("atlas-count").textContent = `${n} of ${features.length} geocoded facilities shown.`;
  }
  Object.keys(LABELS).forEach(k => document.getElementById("src-" + k).addEventListener("change", e => {
    if (e.target.checked) active.add(k); else active.delete(k); draw(); }));
  document.getElementById("known").addEventListener("change", draw);
  fetch("../assets/census.geojson").then(r => r.ok ? r : fetch("assets/census.geojson"))
    .then(r => r.json()).then(g => { features = g.features; draw(); });
})();
</script>
