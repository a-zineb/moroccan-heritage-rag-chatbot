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
  fr: { nextStop: "Prochaine étape :", subtitle: "Carte du voyage", language: "Langue", chat: "Chat", cities: "Les villes du voyage",
        allCities: "← Toutes les villes", ask: "Poser une question", loading: "Chargement de la carte…",
        error: "Impossible de charger les monuments. L'API est-elle lancée ?",
        question: (name) => `Raconte-moi l'histoire de : ${name}`, journey: "Le voyage" },
  en: { nextStop: "Next stop:", subtitle: "Journey map", language: "Language", chat: "Chat", cities: "Cities on the journey",
        allCities: "← All cities", ask: "Ask about it", loading: "Loading the map…",
        error: "Could not load the monuments. Is the API running?",
        question: (name) => `Tell me the story of ${name}`, journey: "The journey" },
  es: { nextStop: "Próxima etapa:", subtitle: "Mapa del viaje", language: "Idioma", chat: "Chat", cities: "Ciudades del viaje",
        allCities: "← Todas las ciudades", ask: "Preguntar", loading: "Cargando el mapa…",
        error: "No se pudieron cargar los monumentos. ¿Está la API en marcha?",
        question: (name) => `Cuéntame la historia de ${name}`, journey: "El viaje" },
  ar: { nextStop: "المحطة التالية:", subtitle: "خريطة الرحلة", language: "اللغة", chat: "المحادثة", cities: "مدن الرحلة",
        allCities: "← كل المدن", ask: "اسأل عنه", loading: "جارٍ تحميل الخريطة…",
        error: "تعذر تحميل المعالم. هل الخادم يعمل؟",
        question: (name) => `احكِ لي قصة ${name}`, journey: "الرحلة" },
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

function applyLanguage() {
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  document.getElementById("subtitle").textContent = t.subtitle;
  document.getElementById("language-label").textContent = t.language;
  const chat = document.getElementById("chat-link");
  chat.textContent = t.chat;
  chat.href = pageUrl("index.html");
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

function popupContent(card) {
  const box = document.createElement("div");
  box.className = "popup";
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
  box.append(title, city, preview, ask);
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
    const marker = L.circleMarker([card.lat, card.lon], {
      radius: 8, color: "#fff", weight: 2, fillColor: city.color, fillOpacity: 0.9,
    }).bindPopup(popupContent(card));
    // Leaflet treats a STRING tooltip as HTML, so we give it an element whose textContent is the name
    const tip = document.createElement("span");
    tip.textContent = card.name;
    marker.bindTooltip(tip);
    groups[card.city].addLayer(marker);
    markers.set(card.id, marker);
  }

  // The journey: one line through all cards in leads_to order (Tangier -> ... -> Marrakech).
  const journey = L.polyline(chainOrder(cards).map((c) => [c.lat, c.lon]), {
    color: "#d98e04", weight: 3, opacity: 0.8, dashArray: "6 6",
  }).addTo(map);

  const overlays = { [t.journey]: journey };
  for (const [id, group] of Object.entries(groups)) overlays[CITIES[id] ? CITIES[id].name : id] = group;
  L.control.layers(null, overlays, { collapsed: true }).addTo(map);
  fillPanel(cards, markers, map);
}

main();
