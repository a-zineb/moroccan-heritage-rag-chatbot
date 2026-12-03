// GenAItext "La route des légendes" page. Plain JavaScript, no framework.
// Flow: GET /cards -> keep the cards that have legends -> group them by city in journey order (Tanger ->
// Marrakech), cards in leads_to order inside a city -> show each legend WORD FOR WORD (French, card text, never
// model text) with the label "tradition, not an established fact" and its sources.
// "Tell me this legend" opens the chat with the question PREFILLED (never sent: no API call by surprise).
// Every text goes through textContent.

const API_URL = "";   // same origin: the API serves this page

const CITIES = {
  "tangier":     { name: "Tanger" },
  "chefchaouen": { name: "Chefchaouen" },
  "fes":         { name: "Fès" },
  "rabat-sale":  { name: "Rabat-Salé" },
  "el-jadida":   { name: "El Jadida" },
  "marrakech":   { name: "Marrakech" },
};

const LABELS = {
  fr: { title: "La route des légendes", photo: "Photo :", language: "Langue", chat: "Chat", map: "Carte",
        intro: "Les légendes de mon guide, ville par ville, dans l'ordre du voyage. Ce sont des traditions racontées sur ces lieux, citées mot pour mot (en français), pas des faits établis.",
        label: "Tradition, pas un fait établi", sources: "Sources :", tell: "Raconte-moi cette légende",
        question: (name) => `Raconte-moi la légende de ${name}`, cityMap: "Voir sur la carte",
        loading: "Chargement des légendes…", error: "Impossible de charger les légendes. L'API est-elle lancée ?" },
  en: { title: "The route of legends", photo: "Photo:", language: "Language", chat: "Chat", map: "Map",
        intro: "The legends of my guide, city by city, in journey order. They are traditions told about these places, quoted word for word (in French), not established facts.",
        label: "Tradition, not an established fact", sources: "Sources:", tell: "Tell me this legend",
        question: (name) => `Tell me the legend of ${name}`, cityMap: "See on the map",
        loading: "Loading the legends…", error: "Could not load the legends. Is the API running?" },
  es: { title: "La ruta de las leyendas", photo: "Foto:", language: "Idioma", chat: "Chat", map: "Mapa",
        intro: "Las leyendas de mi guía, ciudad por ciudad, en el orden del viaje. Son tradiciones contadas sobre estos lugares, citadas palabra por palabra (en francés), no hechos comprobados.",
        label: "Tradición, no un hecho comprobado", sources: "Fuentes:", tell: "Cuéntame esta leyenda",
        question: (name) => `Cuéntame la leyenda de ${name}`, cityMap: "Ver en el mapa",
        loading: "Cargando las leyendas…", error: "No se pudieron cargar las leyendas. ¿Está la API en marcha?" },
  ar: { title: "طريق الأساطير", photo: "صورة:", language: "اللغة", chat: "المحادثة", map: "الخريطة",
        intro: "أساطير دليلي، مدينة بعد مدينة، حسب ترتيب الرحلة. إنها روايات متوارثة عن هذه الأماكن، منقولة حرفيًا (بالفرنسية)، وليست حقائق ثابتة.",
        label: "رواية متوارثة، وليست حقيقة ثابتة", sources: "المصادر:", tell: "احكِ لي هذه الأسطورة",
        question: (name) => `احكِ لي أسطورة ${name}`, cityMap: "عرض على الخريطة",
        loading: "جارٍ تحميل الأساطير…", error: "تعذر تحميل الأساطير. هل الخادم يعمل؟" },
};

const params = new URLSearchParams(window.location.search);
const lang = LABELS[params.get("lang")] ? params.get("lang") : "fr";
const t = LABELS[lang];

function pageUrl(page, extra = {}) {
  const p = new URLSearchParams({ lang, ...extra });
  return `${page}?${p.toString()}`;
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

// Same rule as the map: start at the card no other card points to, then follow leads_to.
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
  for (const c of cards) if (!seen.has(c.id)) order.push(c);
  return order;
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
  fillRouteChips(null);
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  document.title = `GenAItext — ${t.title}`;
  document.getElementById("subtitle").textContent = t.title;
  document.getElementById("language-label").textContent = t.language;
  document.getElementById("intro").textContent = t.intro;
  GenNav.render("legends", lang);           // tab bar + Back (nav.js)
  const select = document.getElementById("language");
  select.value = lang;
  select.addEventListener("change", () => {
    window.location.search = new URLSearchParams({ lang: select.value }).toString();
  });
}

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

function legendCard(card) {
  const article = document.createElement("article");
  article.className = "legend-card";
  const title = document.createElement("h3");
  title.textContent = card.name;
  const city = document.createElement("p");
  city.className = "legend-city";
  city.textContent = CITIES[card.city] ? CITIES[card.city].name : card.city;
  const label = document.createElement("p");
  label.className = "legend-label";
  label.textContent = t.label;
  const photo = photoFigure(card, "legend-photo", t.photo);   // thumbnail of the place (session 9)
  if (photo) article.append(photo);
  article.append(title, city, label);
  for (const legend of card.legends) {
    const quote = document.createElement("blockquote");
    quote.className = "legend-text";
    quote.lang = "fr";                     // the cards are written in French
    quote.dir = "ltr";
    quote.textContent = legend.text;
    article.append(quote);
    const refs = document.createElement("p");
    refs.className = "legend-sources";
    refs.append(`${t.sources} `);
    legend.sources.forEach((source, i) => {
      if (i) refs.append(" · ");
      if (isSafeUrl(source.url)) {
        const link = document.createElement("a");
        link.href = source.url;
        link.textContent = source.title;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        refs.append(link);
      } else {
        refs.append(source.title);
      }
    });
    article.append(refs);
  }
  const tell = document.createElement("a");
  tell.className = "tell-legend";
  tell.href = pageUrl("index.html", { q: t.question(card.name) });   // PREFILLS the chat, never sends
  tell.textContent = t.tell;
  article.append(tell);
  return article;
}

async function main() {
  applyLanguage();
  const status = document.getElementById("status");
  status.textContent = t.loading;
  let cards;
  try {
    const response = await fetch(`${API_URL}/cards`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    cards = await response.json();
  } catch (err) {
    console.error("GenAItext /cards failed:", err);
    status.textContent = t.error;
    return;
  }
  status.textContent = "";
  const order = chainOrder(cards);
  const route = document.getElementById("route");
  for (const [id, city] of Object.entries(CITIES)) {
    const withLegends = order.filter((c) => c.city === id && c.legends && c.legends.length);
    if (!withLegends.length) continue;
    const section = document.createElement("section");
    section.className = "legend-city-section";
    const h2 = document.createElement("h2");
    h2.textContent = city.name;
    const mapLink = document.createElement("a");
    mapLink.className = "legend-city-map";
    mapLink.href = pageUrl("map.html", { city: id });
    mapLink.textContent = t.cityMap;
    section.append(h2, mapLink);
    for (const card of withLegends) section.append(legendCard(card));
    route.append(section);
  }
}

main();
