// GenAItext map page. Plain JavaScript + Leaflet (global "L", loaded from the CDN in map.html).
// Flow: GET /cards -> one circle marker per card, grouped by city -> the journey line in leads_to order.
// City page (map.html?city=fes): zoom on that city and list its cards in leads_to order.
// Every text from the API goes through textContent: popups are DOM elements, never HTML strings.

const API_URL = "";   // same origin: the API serves this page, so "/cards" goes to that server (any port)

// The 6 MVP cities in journey order, with a display name and a marker colour.
const CITIES = {
  "tangier":     { name: "Tanger",      color: "#1f5f8b" },
  "chefchaouen": { name: "Chefchaouen", color: "#3a8dde" },
  "fes":         { name: "Fès",         color: "#8b5a1f" },
  "rabat-sale":  { name: "Rabat-Salé",  color: "#2e7d32" },
  "el-jadida":   { name: "El Jadida",   color: "#6a3d9a" },
  "marrakech":   { name: "Marrakech",   color: "#c0392b" },
};

const LABELS = {
  fr: { replay: "Revoir le voyage", photo: "Photo :", nextStop: "Prochaine étape :", subtitle: "Carte du voyage", language: "Langue", chat: "Chat", cities: "Les villes du voyage",
        allCities: "← Toutes les villes", ask: "Poser une question", loading: "Chargement de la carte…",
        error: "Impossible de charger les monuments. L'API est-elle lancée ?",
        question: (name) => `Raconte-moi l'histoire de : ${name}`, journey: "Le voyage",
        legend: "Légende", legendLabel: "Tradition, pas un fait établi", legendLayer: "📜 Lieux à légende",
        hasLegend: "Ce lieu a une légende", legendRoute: "📜 Route des légendes" },
  en: { replay: "Replay the journey", photo: "Photo:", nextStop: "Next stop:", subtitle: "Journey map", language: "Language", chat: "Chat", cities: "Cities on the journey",
        allCities: "← All cities", ask: "Ask about it", loading: "Loading the map…",
        error: "Could not load the monuments. Is the API running?",
        question: (name) => `Tell me the story of ${name}`, journey: "The journey",
        legend: "Legend", legendLabel: "Tradition, not an established fact", legendLayer: "📜 Places with a legend",
        hasLegend: "This place has a legend", legendRoute: "📜 Route of legends" },
  es: { replay: "Volver a ver el viaje", photo: "Foto:", nextStop: "Próxima etapa:", subtitle: "Mapa del viaje", language: "Idioma", chat: "Chat", cities: "Ciudades del viaje",
        allCities: "← Todas las ciudades", ask: "Preguntar", loading: "Cargando el mapa…",
        error: "No se pudieron cargar los monumentos. ¿Está la API en marcha?",
        question: (name) => `Cuéntame la historia de ${name}`, journey: "El viaje",
        legend: "Leyenda", legendLabel: "Tradición, no un hecho comprobado", legendLayer: "📜 Lugares con leyenda",
        hasLegend: "Este lugar tiene una leyenda", legendRoute: "📜 Ruta de las leyendas" },
  ar: { replay: "إعادة عرض الرحلة", photo: "صورة:", nextStop: "المحطة التالية:", subtitle: "خريطة الرحلة", language: "اللغة", chat: "المحادثة", cities: "مدن الرحلة",
        allCities: "← كل المدن", ask: "اسأل عنه", loading: "جارٍ تحميل الخريطة…",
        error: "تعذر تحميل المعالم. هل الخادم يعمل؟",
        question: (name) => `احكِ لي قصة ${name}`, journey: "الرحلة",
        legend: "أسطورة", legendLabel: "رواية متوارثة، وليست حقيقة ثابتة", legendLayer: "📜 أماكن ذات أسطورة",
        hasLegend: "لهذا المكان أسطورة", legendRoute: "📜 طريق الأساطير" },
};

// URL parameters: ?city=fes (city page) and ?lang=en (UI language). Unknown values are ignored.
const params = new URLSearchParams(window.location.search);
const lang = LABELS[params.get("lang")] ? params.get("lang") : "fr";
const cityParam = CITIES[params.get("city")] ? params.get("city") : null;
const t = LABELS[lang];

// Build a link to this page or to the chat page, keeping the language.
function pageUrl(page, extra = {}) {
  const p = new URLSearchParams({ lang, ...extra });
  return `${page}?${p.toString()}`;
}

// Header chips: the 6-city route, each linking to that city's map page (Arabic names in Arabic).
const CITY_NAMES_AR = { "tangier": "طنجة", "chefchaouen": "شفشاون", "fes": "فاس", "rabat-sale": "الرباط-سلا",
                        "el-jadida": "الجديدة", "marrakech": "مراكش" };
const ROUTE_LABEL = { fr: "Le voyage", en: "The journey", es: "El viaje", ar: "الرحلة" };
function fillRouteChips(current) {
  const chips = document.getElementById("route-chips");
  chips.setAttribute("aria-label", ROUTE_LABEL[lang]);
  for (const link of chips.querySelectorAll("a[data-city]")) {
    const id = link.dataset.city;
    link.textContent = lang === "ar" ? CITY_NAMES_AR[id] : CITIES[id].name;
    link.href = pageUrl("map.html", { city: id });
    if (id === current) link.setAttribute("aria-current", "page");
  }
}

function applyLanguage() {
  fillRouteChips(cityParam);
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  document.getElementById("subtitle").textContent = t.subtitle;
  document.getElementById("language-label").textContent = t.language;
  GenNav.render("map", lang);               // tab bar + Back (nav.js)
  const select = document.getElementById("language");
  select.value = lang;
  // changing the language reloads the page with ?lang=..., keeping the city
  select.addEventListener("change", () => {
    const p = new URLSearchParams(window.location.search);
    p.set("lang", select.value);
    window.location.search = p.toString();
  });
}

// Cards in leads_to order: start at the card no other card (of the given set) points to, then follow
// leads_to while the next card is in the set. Works for all 42 cards (the journey) and for one city.
function chainOrder(cards) {
  const byId = new Map(cards.map((c) => [c.id, c]));
  const targets = new Set(cards.map((c) => c.leads_to).filter((id) => byId.has(id)));
  const start = cards.find((c) => !targets.has(c.id));
  const order = [];
  const seen = new Set();
  for (let c = start; c && !seen.has(c.id); c = byId.get(c.leads_to)) {
    seen.add(c.id);
    order.push(c);
  }
  // a card off the chain (should not happen: tested in tests/test_api.py) is still shown, at the end
  for (const c of cards) if (!seen.has(c.id)) order.push(c);
  return order;
}

// Popup = name + French preview + "Ask about it" link to the chat with a prefilled question
// + "Next stop: <name>" (its leads_to card): a button that moves the map to that card and opens its popup.
// byId and markers are filled in main() before any popup can be opened.
const byId = new Map();
const markers = new Map();
let leafletMap = null;   // the Leaflet map, set in main()

// Our own photos only (a path served by the API), always shown WITH credit, license and the Commons page.
const IMAGE_PATH = /^\/images\/[a-z0-9-]+\/[a-z0-9-]+\.jpe?g$/i;
function photoFigure(card, className, label) {
  if (!card.image || !IMAGE_PATH.test(card.image) || !card.image_credit || !card.image_license) return null;
  const figure = document.createElement("figure");
  figure.className = className;
  const img = document.createElement("img");
  img.src = card.image;
  img.alt = card.name;
  img.loading = "lazy";
  const caption = document.createElement("figcaption");
  caption.append(`${label} ${card.image_credit} · ${card.image_license}`);
  if (isSafeUrl(card.image_source)) {
    caption.append(" · ");
    const link = document.createElement("a");
    link.href = card.image_source;
    link.textContent = "Wikimedia Commons";
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    caption.appendChild(link);
  }
  figure.append(img, caption);
  return figure;
}

// Only http(s) links are clickable (a "javascript:" URL would run code).
function isSafeUrl(url) {
  try {
    const u = new URL(url);
    return u.protocol === "https:" || u.protocol === "http:";
  } catch {
    return false;
  }
}

function popupContent(card) {
  const box = document.createElement("div");
  box.className = "popup";
  const photo = photoFigure(card, "popup-photo", t.photo);   // free-licensed photo, always with its credit
  if (photo) box.append(photo);
  const title = document.createElement("strong");
  title.textContent = card.name;
  const city = document.createElement("div");
  city.className = "popup-city";
  city.textContent = CITIES[card.city] ? CITIES[card.city].name : card.city;
  const preview = document.createElement("p");
  preview.lang = "fr";                      // the preview is always French (the cards are French)
  preview.textContent = card.preview;
  const ask = document.createElement("a");
  ask.href = pageUrl("index.html", { q: t.question(card.name) });
  ask.textContent = t.ask;
  box.append(title, city, preview);
  if (card.legends && card.legends.length) box.append(legendSection(card));
  box.append(ask);
  const next = byId.get(card.leads_to);
  if (next) {                              // none for the last card (jardin-majorelle)
    const nextStop = document.createElement("button");
    nextStop.type = "button";
    nextStop.className = "popup-next";
    nextStop.textContent = `${t.nextStop} ${next.name}`;
    nextStop.addEventListener("click", () => {
      const m = markers.get(next.id);
      leafletMap.setView(m.getLatLng(), Math.max(leafletMap.getZoom(), 14));
      m.openPopup();
    });
    box.append(nextStop);
  }
  return box;
}

// Popup section "Legend": the card's Légendes bullets word for word (French, card text only), with the
// label "tradition, not an established fact". textContent only.
function legendSection(card) {
  const section = document.createElement("div");
  section.className = "popup-legend";
  const head = document.createElement("div");
  head.className = "popup-legend-title";
  head.textContent = `📜 ${t.legend}`;
  const label = document.createElement("div");
  label.className = "legend-label";
  label.textContent = t.legendLabel;
  section.append(head, label);
  for (const legend of card.legends) {
    const quote = document.createElement("blockquote");
    quote.className = "legend-text";
    quote.lang = "fr";
    quote.dir = "ltr";
    quote.textContent = legend.text;
    section.append(quote);
  }
  return section;
}

// Badge "📜" for a card with legends (city page list); the emoji is hidden from screen readers, which get
// the sentence "This place has a legend" instead.
function legendBadge() {
  const badge = document.createElement("span");
  badge.className = "legend-badge";
  const icon = document.createElement("span");
  icon.setAttribute("aria-hidden", "true");
  icon.textContent = "📜";
  const sr = document.createElement("span");
  sr.className = "visually-hidden";
  sr.textContent = t.hasLegend;
  badge.append(icon, sr);
  return badge;
}

// Hover tooltip: the name + the French preview. An ELEMENT, filled with textContent, because Leaflet
// treats a STRING tooltip as HTML.
function tooltipContent(card) {
  const tip = document.createElement("span");
  tip.className = "map-tip";
  const name = document.createElement("strong");
  name.textContent = card.name;
  const preview = document.createElement("span");
  preview.lang = "fr";
  preview.textContent = card.preview;
  tip.append(name, document.createElement("br"), preview);
  return tip;
}

// Photo marker (only the cards whose front matter has a licensed image): a small round photo.
function photoIcon(card, color) {
  const img = document.createElement("img");
  img.src = card.image;
  img.alt = "";                            // decorative: the tooltip and popup give the name
  img.loading = "lazy";
  img.className = "photo-marker-img";
  img.style.borderColor = color;
  return L.divIcon({ className: "photo-marker", html: img, iconSize: [40, 40], iconAnchor: [20, 20],
                     popupAnchor: [0, -20], tooltipAnchor: [20, 0] });
}

// A card WITHOUT a photo: the site emblem in the same 40 px round frame (an empty dot looked broken).
function emblemIcon(color) {
  const box = document.createElement("span");
  box.className = "emblem-marker";
  box.style.borderColor = color;
  box.append(GenNav.emblem(34));           // SVG built with DOM calls (no markup string)
  return L.divIcon({ className: "photo-marker", html: box, iconSize: [40, 40], iconAnchor: [20, 20],
                     popupAnchor: [0, -20], tooltipAnchor: [20, 0] });
}

// The journey line, drawn city by city (Tanger, then Chefchaouen, ...) in about 7 s. Each city gets
// the same time; inside a city its points are added one by one. With "reduce motion" set in the
// system, the AUTOMATIC drawing on load is done at once (no animation); an explicit click on
// "Replay the journey" always animates (the user asked for it). Bug fixed 2026-12-02: with Windows
// animations off, the replay button used to redraw the full line at once, so it seemed to do nothing.
//
// Bug fixed 2026-12-03: on a CITY page the replay still drew the whole route in 7 s (about 1.2 s per city), so
// the visible city was redrawn in about a second and the remaining time was spent off-screen (in Marrakech, the
// last city, the line even vanished for about 6 s). Now a city page animates only its own stretch, from the last
// stop of the previous city, over CITY_MS; the rest of the route is shown at once.
const JOURNEY_MS = 7000;
const CITY_MS = 4000;
let journeyFrame = null;

function reducedMotion() {
  return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function drawJourney(line, order, explicit = false, city = null) {
  const points = order.map((c) => [c.lat, c.lon]);
  if (journeyFrame !== null) cancelAnimationFrame(journeyFrame);
  journeyFrame = null;
  if (!explicit && reducedMotion()) {
    line.setLatLngs(points);
    return;
  }
  const inCity = order.map((c, i) => (c.city === city ? i : -1)).filter((i) => i >= 0);
  if (inCity.length) {
    animateStretch(line, points, Math.max(0, inCity[0] - 1), inCity[inCity.length - 1] + 1);
    return;
  }
  // ends[k] = index just after the last card of the k-th city on the route
  const ends = [];
  order.forEach((c, i) => { if (i === order.length - 1 || order[i + 1].city !== c.city) ends.push(i + 1); });
  const perCity = JOURNEY_MS / ends.length;
  const start = performance.now();
  line.setLatLngs([]);
  const frame = (now) => {
    const elapsed = now - start;
    if (elapsed >= JOURNEY_MS) {
      line.setLatLngs(points);
      journeyFrame = null;
      return;
    }
    const k = Math.floor(elapsed / perCity);
    const from = k === 0 ? 0 : ends[k - 1];
    const share = (elapsed - k * perCity) / perCity;
    line.setLatLngs(points.slice(0, from + Math.max(1, Math.ceil(share * (ends[k] - from)))));
    journeyFrame = requestAnimationFrame(frame);
  };
  journeyFrame = requestAnimationFrame(frame);
}

// Draw points[from .. to-1] over CITY_MS, the last segment growing smoothly; the route before `from` is shown at
// once and the rest of the route is added at the end.
function animateStretch(line, points, from, to) {
  const stretch = points.slice(from, to);
  const steps = stretch.length - 1;
  if (steps < 1) {
    line.setLatLngs(points);
    return;
  }
  const before = points.slice(0, from);
  const start = performance.now();
  const frame = (now) => {
    const f = Math.max(0, (now - start) / CITY_MS);   // the first frame's time can be just BEFORE `start`
    if (f >= 1) {
      line.setLatLngs(points);
      journeyFrame = null;
      return;
    }
    const pos = f * steps;
    const i = Math.floor(pos);
    const r = pos - i;
    const [a, b] = [stretch[i], stretch[i + 1]];
    line.setLatLngs([...before, ...stretch.slice(0, i + 1), [a[0] + (b[0] - a[0]) * r, a[1] + (b[1] - a[1]) * r]]);
    journeyFrame = requestAnimationFrame(frame);
  };
  line.setLatLngs(before);
  journeyFrame = requestAnimationFrame(frame);
}

function showStatus(text) {
  document.getElementById("panel-status").textContent = text;
}

// Left panel: on the overview, links to the 6 city pages; on a city page, its cards in order.
function fillPanel(cards, markers, map) {
  const title = document.getElementById("panel-title");
  const list = document.getElementById("panel-list");
  list.replaceChildren();
  if (!cityParam) {
    title.textContent = t.cities;
    for (const [id, city] of Object.entries(CITIES)) {
      const item = document.createElement("li");
      const link = document.createElement("a");
      link.href = pageUrl("map.html", { city: id });
      link.textContent = city.name;
      item.appendChild(link);
      list.appendChild(item);
    }
    return;
  }
  title.textContent = CITIES[cityParam].name;
  for (const card of chainOrder(cards.filter((c) => c.city === cityParam))) {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "panel-card";
    button.textContent = card.name;
    if (card.legends && card.legends.length) button.append(" ", legendBadge());
    button.addEventListener("click", () => {      // centre the map on it and open its popup
      map.setView(markers.get(card.id).getLatLng(), Math.max(map.getZoom(), 15));
      markers.get(card.id).openPopup();
    });
    item.appendChild(button);
    list.appendChild(item);
  }
  const back = document.createElement("a");
  back.href = pageUrl("map.html");
  back.textContent = t.allCities;
  back.className = "panel-back";
  list.after(back);
}

async function main() {
  applyLanguage();
  showStatus(t.loading);
  if (typeof L === "undefined") {          // Leaflet blocked (offline, or SRI mismatch)
    showStatus(t.error);
    return;
  }
  const map = L.map("map");
  leafletMap = map;
  // Leaflet measures its box once; when the box changes size (window resize, the header wrapping, a phone
  // turning) it must be told, or parts of the map stay grey. Watch the box itself, not only the window.
  if (window.ResizeObserver) new ResizeObserver(() => map.invalidateSize()).observe(document.getElementById("map"));
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);

  let cards;
  try {
    const response = await fetch(`${API_URL}/cards`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    cards = await response.json();
  } catch (err) {
    console.error("GenAItext /cards failed:", err);
    map.setView([31.8, -7.0], 6);           // still show Morocco
    showStatus(t.error);
    return;
  }
  showStatus("");

  // Set the view FIRST: Leaflet cannot draw vector layers (circle markers, the line) on a map that
  // has no centre/zoom yet ("Cannot read properties of undefined (reading 'intersects')").
  // City page: fit the city's cards; overview: fit everything.
  const shown = cityParam ? cards.filter((c) => c.city === cityParam) : cards;
  map.fitBounds(L.latLngBounds(shown.map((c) => [c.lat, c.lon])), { padding: [30, 30] });

  // One layer group per city: the layer control can show / hide a whole city.
  const groups = {};
  for (const card of cards) byId.set(card.id, card);
  for (const card of cards) {
    const city = CITIES[card.city] || { name: card.city, color: "#555" };
    if (!groups[card.city]) groups[card.city] = L.layerGroup().addTo(map);
    const icon = card.image ? photoIcon(card, city.color) : emblemIcon(city.color);
    const marker = L.marker([card.lat, card.lon], { icon, alt: card.name }).bindPopup(popupContent(card));
    marker.bindTooltip(tooltipContent(card));
    groups[card.city].addLayer(marker);
    markers.set(card.id, marker);
  }

  // The journey: one line through all cards in leads_to order (Tangier -> ... -> Marrakech),
  // drawn city by city; "Replay the journey" draws it again.
  const order = chainOrder(cards);
  const journey = L.polyline([], { color: "#d98e04", weight: 3, opacity: 0.8, dashArray: "6 6" }).addTo(map);
  drawJourney(journey, order, false, cityParam);
  const replay = document.createElement("button");
  replay.type = "button";
  replay.id = "replay";
  replay.className = "replay";
  replay.textContent = t.replay;
  replay.addEventListener("click", () => {
    if (!map.hasLayer(journey)) journey.addTo(map);   // the layer control may have hidden it
    drawJourney(journey, order, true, cityParam);   // explicit click: always animate (the open city only)
  });
  document.getElementById("panel").appendChild(replay);

  // "Places with a legend": a 📜 badge next to every card that has a Légendes bullet (click = its popup).
  const legendLayer = L.layerGroup().addTo(map);
  for (const card of cards.filter((c) => c.legends && c.legends.length)) {
    const icon = document.createElement("span");
    icon.className = "legend-marker";
    icon.textContent = "📜";
    const badge = L.marker([card.lat, card.lon], {
      icon: L.divIcon({ className: "legend-marker-wrap", html: icon, iconSize: [22, 22], iconAnchor: [-6, 24] }),
      alt: `${card.name}: ${t.hasLegend}`, keyboard: false,
    });
    badge.on("click", () => markers.get(card.id).openPopup());
    legendLayer.addLayer(badge);
  }

  // "Route of legends": a line joining ONLY the cards with a legend, in leads_to (journey) order. Hidden by
  // default (the layer control shows it), so the overview stays readable.
  const legendRoute = L.polyline(order.filter((c) => c.legends && c.legends.length).map((c) => [c.lat, c.lon]),
                                 { color: "#7b2d8e", weight: 3, opacity: 0.85 });

  const overlays = { [t.journey]: journey, [t.legendLayer]: legendLayer, [t.legendRoute]: legendRoute };
  for (const [id, group] of Object.entries(groups)) overlays[CITIES[id] ? CITIES[id].name : id] = group;
  L.control.layers(null, overlays, { collapsed: true }).addTo(map);
  fillPanel(cards, markers, map);
}

main();
