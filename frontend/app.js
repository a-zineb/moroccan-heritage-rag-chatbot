// GenAItext chat page logic. Plain JavaScript, no framework.
// Flow: the user types a question -> POST /chat -> show the answer, the agent used and the sources.

// The API address: "" = SAME ORIGIN. The page is served BY the API, so fetch("/chat") goes to the
// server that sent the page, whatever its port (8000, 8001...). No hard-coded host or port.
// Consequence: the page only works when the API serves it (not as a file:// page, not from another
// server): see frontend/README.md.
const API_URL = "";

// Interface labels per language (the answers themselves come from the guide).
const LABELS = {
  fr: { newChat: "Nouvelle conversation", photo: "Photo :", photoCredits: "Photos :", history: "Conversations", historyEmpty: "Aucune conversation pour l'instant.", deleteConv: "Supprimer la conversation", close: "Fermer", journey: "Continuer le voyage →", nextStep: "Prochaine étape :", askNext: (name) => `Raconte-moi ${name}`,
        map: "Carte", rate: "Cette réponse vous a-t-elle aidé ?", star: "étoile(s)", comment: "Commentaire (facultatif)",
        sendRating: "Envoyer l'avis", thanks: "Merci pour votre avis !", ratingError: "Avis non envoyé. Réessayez.",
        subtitle: "Guide du patrimoine marocain", language: "Langue", send: "Envoyer",
        placeholder: "Posez une question sur une ville, un monument, une légende…",
        agent: "Agent", city: "Ville", sources: "Sources", thinking: "Le guide réfléchit…",
        route: "Le voyage", welcomeTitle: "Bienvenue sur la route du patrimoine", welcomeText: "De Tanger à Marrakech : six villes, une seule route. Choisissez une ville sur la carte, ou posez une question sur un monument ou une légende.", examplesTitle: "Exemples de questions (ils remplissent la question, à vous d'envoyer) :", citiesTitle: "Les six villes du voyage", stepLabel: "Étape", agents: { raconter: "Conteur", verifier: "Vérification", planifier: "Programme", comparer: "Comparaison", filtrer: "Sélection", hors_sujet: "Hors sujet" },
        legendTitle: "📜 La légende de ce lieu", legendLabel: "Tradition, pas un fait établi",
        error: "Le guide est momentanément indisponible. Réessayez dans un instant." },
  en: { newChat: "New conversation", photo: "Photo:", photoCredits: "Photos:", history: "Conversations", historyEmpty: "No conversation yet.", deleteConv: "Delete the conversation", close: "Close", journey: "Continue the journey →", nextStep: "Next stop:", askNext: (name) => `Tell me about ${name}`,
        map: "Map", rate: "Was this answer helpful?", star: "star(s)", comment: "Comment (optional)",
        sendRating: "Send feedback", thanks: "Thank you for your feedback!", ratingError: "Feedback not sent. Please try again.",
        subtitle: "Guide to Moroccan heritage", language: "Language", send: "Send",
        placeholder: "Ask about a city, a monument, a legend…",
        agent: "Agent", city: "City", sources: "Sources", thinking: "The guide is thinking…",
        route: "The journey", welcomeTitle: "Welcome to the heritage route", welcomeText: "From Tangier to Marrakesh: six cities, one route. Pick a city on the map, or ask about a monument or a legend.", examplesTitle: "Example questions (they fill in the question; you press Send):", citiesTitle: "The six cities of the journey", stepLabel: "Stop", agents: { raconter: "Storyteller", verifier: "Fact check", planifier: "Itinerary", comparer: "Comparison", filtrer: "Selection", hors_sujet: "Off topic" },
        legendTitle: "📜 The legend of this place", legendLabel: "Tradition, not an established fact",
        error: "The guide is temporarily unavailable. Please try again in a moment." },
  es: { newChat: "Nueva conversación", photo: "Foto:", photoCredits: "Fotos:", history: "Conversaciones", historyEmpty: "Aún no hay conversaciones.", deleteConv: "Eliminar la conversación", close: "Cerrar", journey: "Continuar el viaje →", nextStep: "Próxima etapa:", askNext: (name) => `Cuéntame sobre ${name}`,
        map: "Mapa", rate: "¿Te ha sido útil esta respuesta?", star: "estrella(s)", comment: "Comentario (opcional)",
        sendRating: "Enviar opinión", thanks: "¡Gracias por tu opinión!", ratingError: "Opinión no enviada. Inténtalo de nuevo.",
        subtitle: "Guía del patrimonio marroquí", language: "Idioma", send: "Enviar",
        placeholder: "Pregunta sobre una ciudad, un monumento, una leyenda…",
        agent: "Agente", city: "Ciudad", sources: "Fuentes", thinking: "La guía está pensando…",
        route: "El viaje", welcomeTitle: "Bienvenido a la ruta del patrimonio", welcomeText: "De Tánger a Marrakech: seis ciudades, una sola ruta. Elige una ciudad en el mapa o pregunta sobre un monumento o una leyenda.", examplesTitle: "Preguntas de ejemplo (rellenan la pregunta; tú la envías):", citiesTitle: "Las seis ciudades del viaje", stepLabel: "Etapa", agents: { raconter: "Narrador", verifier: "Verificación", planifier: "Itinerario", comparer: "Comparación", filtrer: "Selección", hors_sujet: "Fuera de tema" },
        legendTitle: "📜 La leyenda de este lugar", legendLabel: "Tradición, no un hecho comprobado",
        error: "La guía no está disponible en este momento. Inténtalo de nuevo." },
  ar: { newChat: "محادثة جديدة", photo: "صورة:", photoCredits: "الصور:", history: "المحادثات", historyEmpty: "لا توجد محادثات بعد.", deleteConv: "حذف المحادثة", close: "إغلاق", journey: "واصل الرحلة ←", nextStep: "المحطة التالية:", askNext: (name) => `احكِ لي عن ${name}`,
        map: "الخريطة", rate: "هل كانت هذه الإجابة مفيدة؟", star: "نجوم", comment: "تعليق (اختياري)",
        sendRating: "إرسال التقييم", thanks: "شكرًا على تقييمك!", ratingError: "لم يتم إرسال التقييم. حاول مرة أخرى.",
        subtitle: "دليل التراث المغربي", language: "اللغة", send: "إرسال",
        placeholder: "اسأل عن مدينة أو معلم أو أسطورة…",
        agent: "الوكيل", city: "المدينة", sources: "المصادر", thinking: "الدليل يفكر…",
        route: "الرحلة", welcomeTitle: "مرحبًا بك في طريق التراث", welcomeText: "من طنجة إلى مراكش: ست مدن وطريق واحد. اختر مدينة على الخريطة، أو اسأل عن معلم أو أسطورة.", examplesTitle: "أمثلة على الأسئلة (تملأ السؤال، وأنت من يرسله):", citiesTitle: "مدن الرحلة الست", stepLabel: "المحطة", agents: { raconter: "الراوي", verifier: "التحقق", planifier: "البرنامج", comparer: "المقارنة", filtrer: "الاختيار", hors_sujet: "خارج الموضوع" },
        legendTitle: "📜 أسطورة هذا المكان", legendLabel: "رواية متوارثة، وليست حقيقة ثابتة",
        error: "الدليل غير متاح مؤقتًا. يرجى المحاولة بعد قليل." },
};

// The 6 cities of the route (header chips -> that city's map page). Arabic gets Arabic names.
const ROUTE = ["tangier", "chefchaouen", "fes", "rabat-sale", "el-jadida", "marrakech"];
const CITY_NAMES = {
  latin: { "tangier": "Tanger", "chefchaouen": "Chefchaouen", "fes": "Fès", "rabat-sale": "Rabat-Salé",
           "el-jadida": "El Jadida", "marrakech": "Marrakech" },
  ar: { "tangier": "طنجة", "chefchaouen": "شفشاون", "fes": "فاس", "rabat-sale": "الرباط-سلا",
        "el-jadida": "الجديدة", "marrakech": "مراكش" },
};

// Welcome examples = questions that worked in committed eval runs (docs/demo_script.md), in their own
// language. A click PREFILLS the question; it is never sent automatically.
const EXAMPLES = [
  "Raconte-moi l'histoire du Chellah.",
  "¿Es verdad que Hércules se alojó en las grutas de Tánger antes de recoger las manzanas de oro de las Hespérides?",
  "Que faire en une journée à Fès ?",
  "Médersa Bou Inania ou médersa Ben Youssef : laquelle visiter ?",
  "Tell me the story of the Koutoubia.",
  "Quel temps fera-t-il demain à Paris ?",
];

// Conversation memory (docs/memory_design.md): a random session id, 32 hex chars like a uuid4 without
// dashes. The server remembers, per session, only the last answered turn's city and card (30 min), so "And how
// much is the entrance?" refers to it. Since 2026-12-03 (reviewer decision) the id and the conversation's
// messages are kept in sessionStorage by conversations.js (this tab only, deleted when the tab closes; no
// localStorage, no cookie): going to the map and back restores the chat; "New conversation" starts a new id.
// crypto.getRandomValues works on http pages too (crypto.randomUUID needs https or localhost).
function newSessionId() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;     // uuid version 4
  bytes[8] = (bytes[8] & 0x3f) | 0x80;     // uuid variant
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}
const store = ConversationStore.load();
let sessionId = store.conversations.some((c) => c.id === store.current) ? store.current : newSessionId();
store.current = sessionId;
ConversationStore.save(store);

// Page elements.
const form = document.getElementById("chat-form");
const input = document.getElementById("question");
const sendButton = document.getElementById("send");
const messages = document.getElementById("messages");
const languageSelect = document.getElementById("language");
const newChatButton = document.getElementById("new-chat");
const welcome = document.getElementById("welcome");
const historyPanel = document.getElementById("history");
const historyList = document.getElementById("history-list");
const historyToggle = document.getElementById("history-toggle");
const historyBackdrop = document.getElementById("history-backdrop");

// Current UI language (sent to the API; the coordinator still detects the question's language).
function currentLanguage() {
  return languageSelect.value;
}

// Apply the labels of the chosen language; Arabic switches the whole page to right-to-left.
function applyLanguage() {
  const lang = currentLanguage();
  const t = LABELS[lang];
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  document.getElementById("subtitle").textContent = t.subtitle;
  document.getElementById("language-label").textContent = t.language;
  sendButton.textContent = t.send;
  newChatButton.textContent = t.newChat;
  input.placeholder = t.placeholder;
  GenNav.render("chat", lang);             // tab bar (nav.js): the other pages open in the same language
  const names = lang === "ar" ? CITY_NAMES.ar : CITY_NAMES.latin;
  const chips = document.getElementById("route-chips");
  chips.setAttribute("aria-label", t.route);
  for (const link of chips.querySelectorAll("a[data-city]")) {
    link.textContent = names[link.dataset.city];
    link.href = `map.html?city=${encodeURIComponent(link.dataset.city)}&lang=${encodeURIComponent(lang)}`;
  }
  document.getElementById("history-title").textContent = t.history;
  document.getElementById("history-close").setAttribute("aria-label", t.close);
  historyToggle.textContent = `☰ ${t.history}`;
  renderHistory();
  document.getElementById("welcome-title").textContent = t.welcomeTitle;
  document.getElementById("welcome-text").textContent = t.welcomeText;
  document.getElementById("examples-title").textContent = t.examplesTitle;
  showPhotoCredits();
  updateCityCards();
}

// Example chips of the welcome panel (built once: the questions do not depend on the UI language).
function buildExamples() {
  const box = document.getElementById("examples");
  for (const question of EXAMPLES) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "example-chip";
    chip.textContent = question;
    chip.dir = "auto";
    chip.addEventListener("click", () => {       // PREFILL only: the user reads it and presses Send
      input.value = question;
      input.focus();
    });
    box.appendChild(chip);
  }
}

// Welcome city cards: one per city, in journey order. Name (UI language), the first line of the city's FIRST
// card preview (French, word for word from /cards; empty until it loads or if /cards fails), a CSS zellige tile.
// Each card is a link to that city's map page. All texts via textContent.
const cityCards = new Map();               // city id -> { link, name, desc }
function buildCityCards() {
  const list = document.getElementById("city-cards");
  ROUTE.forEach((id, i) => {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.className = "city-card";
    const tile = document.createElement("span");
    tile.className = `city-tile tile-${id}`;
    tile.setAttribute("aria-hidden", "true");
    const step = document.createElement("span");
    step.className = "city-step";
    step.textContent = String(i + 1);
    tile.appendChild(step);
    const text = document.createElement("span");
    text.className = "city-text";
    const name = document.createElement("strong");
    name.className = "city-name";
    const desc = document.createElement("span");
    desc.className = "city-desc";
    desc.lang = "fr";                      // card text is French
    desc.dir = "ltr";
    text.append(name, desc);
    link.append(tile, text);
    item.appendChild(link);
    list.appendChild(item);
    cityCards.set(id, { link, name, desc });
  });
}
function updateCityCards() {
  const lang = currentLanguage();
  const t = LABELS[lang];
  const names = lang === "ar" ? CITY_NAMES.ar : CITY_NAMES.latin;
  document.getElementById("city-cards").setAttribute("aria-label", t.citiesTitle);
  ROUTE.forEach((id, i) => {
    const card = cityCards.get(id);
    if (!card) return;
    card.name.textContent = names[id];
    card.link.href = `map.html?city=${encodeURIComponent(id)}&lang=${encodeURIComponent(lang)}`;
    card.link.setAttribute("aria-label", `${t.stepLabel} ${i + 1} : ${names[id]}${card.desc.textContent ? ` — ${card.desc.textContent}` : ""}`);
  });
}
// The city's first card = the one no other card of the same city leads to (same rule as the map).
async function loadCityPreviews() {
  try {
    const response = await fetch(`${API_URL}/cards`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const cards = await response.json();
    const credits = [];
    for (const id of ROUTE) {
      const own = cards.filter((c) => c.city === id);
      const targets = new Set(own.map((c) => c.leads_to));
      const first = own.find((c) => !targets.has(c.id));
      const card = cityCards.get(id);
      if (first && card && typeof first.preview === "string") card.desc.textContent = first.preview;
      if (first && card && first.image && isSafeImage(first.image) && first.image_credit && first.image_license) {
        const img = document.createElement("img");   // the photo of the city's first card, over the zellige tile
        img.className = "city-photo";
        img.src = first.image;
        img.alt = first.name;
        img.loading = "lazy";
        card.link.querySelector(".city-tile").prepend(img);
        credits.push(first);
      }
    }
    showPhotoCredits(credits);
    updateCityCards();
  } catch (err) {
    console.warn("GenAItext /cards (welcome) not loaded:", err);   // the cards still show the city names
  }
}

// The welcome city photos' attribution, under the cards: "Photos: Médina de Tanger: Author, via Wikimedia
// Commons (CC BY-SA 4.0 …) · …". Kept in a variable so a language change only rewrites the label.
let welcomeCredits = [];
function showPhotoCredits(list) {
  if (list) welcomeCredits = list;
  const box = document.getElementById("photo-credits");
  box.replaceChildren();
  if (!welcomeCredits.length) return;
  box.append(`${LABELS[currentLanguage()].photoCredits} `);
  welcomeCredits.forEach((card, i) => {
    if (i) box.append(" · ");
    box.append(`${card.name} : ${card.image_credit} (${card.image_license})`);
    if (isSafeUrl(card.image_source)) {
      box.append(" ");
      const link = document.createElement("a");
      link.href = card.image_source;
      link.textContent = "↗";
      link.setAttribute("aria-label", `Wikimedia Commons : ${card.name}`);
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      box.appendChild(link);
    }
  });
}

// The welcome panel is shown only while the conversation is empty.
function updateWelcome() {
  welcome.hidden = messages.children.length > 0;
}

// Add one message bubble. textContent (never innerHTML) for any text that comes from the user or the
// API: the browser shows it as text, so it can never inject HTML or scripts into the page.
function addMessage(kind, text, scroll = true) {
  const div = document.createElement("div");
  div.className = `message ${kind}`;
  div.dir = "auto";                        // a French question in the Arabic UI stays left-to-right
  div.textContent = text;
  if (scroll) div.classList.add("fade-in"); // new messages fade in (CSS; none with reduced motion), not restored ones
  messages.appendChild(div);
  updateWelcome();
  if (scroll) div.scrollIntoView({ behavior: "smooth", block: "end" });
  return div;
}

// "Thinking" indicator: three dots (animated with CSS; still when the system asks for reduced motion).
function setThinking(bubble, text) {
  bubble.replaceChildren();
  bubble.classList.add("thinking");
  const dots = document.createElement("span");
  dots.className = "dots";
  dots.setAttribute("aria-hidden", "true");
  for (let i = 0; i < 3; i++) dots.appendChild(document.createElement("span"));
  const label = document.createElement("span");
  label.textContent = text;
  bubble.append(dots, label);
}

// The answer as a card: a coloured badge with the agent, then the text. Lines starting with "> " (bullets
// quoted word for word from the guide) become <blockquote>; "**name**" becomes <strong>. Everything is set
// with textContent / createElement, so the answer can never inject HTML.
function inlineBold(parent, line) {
  line.split("**").forEach((part, i) => {
    if (!part) return;
    if (i % 2 === 1) {
      const strong = document.createElement("strong");
      strong.textContent = part;
      parent.appendChild(strong);
    } else {
      parent.append(part);
    }
  });
}

function renderAnswer(bubble, data) {
  const t = LABELS[currentLanguage()];
  bubble.replaceChildren();
  bubble.classList.remove("thinking");
  bubble.classList.add("answer-card");
  const head = document.createElement("div");
  head.className = "answer-head";
  const badge = document.createElement("span");
  badge.className = `agent-badge agent-${String(data.agent).replace(/[^a-z_]/g, "")}`;
  badge.textContent = (t.agents && t.agents[data.agent]) || data.agent;
  head.append(GenNav.emblem(40), badge);   // the guide's avatar (nav.js) + which agent answered
  bubble.appendChild(head);
  const body = document.createElement("div");
  body.className = "answer-body";
  let quote = null;
  for (const line of String(data.answer).split("\n")) {
    if (line.startsWith("> ")) {
      if (!quote) {
        quote = document.createElement("blockquote");
        quote.lang = "fr";                 // quoted bullets are the guide's French text
        quote.dir = "ltr";
        body.appendChild(quote);
      }
      const p = document.createElement("p");
      inlineBold(p, line.slice(2));
      quote.appendChild(p);
      continue;
    }
    quote = null;
    if (!line.trim()) continue;
    const p = document.createElement("p");
    p.dir = "auto";                        // each paragraph takes the direction of its own text
    inlineBold(p, line);
    body.appendChild(p);
  }
  bubble.appendChild(body);
}

// Only http(s) links are shown as links (a "javascript:" URL would run code when clicked).
function isSafeUrl(url) {
  try {
    const u = new URL(url);
    return u.protocol === "https:" || u.protocol === "http:";
  } catch {
    return false;
  }
}

// Our own photos only: a path served by the API (data/images), never an outside address.
function isSafeImage(url) {
  return typeof url === "string" && ConversationStore.IMAGE.test(url);
}

// "Photo: Author, via Wikimedia Commons · CC BY-SA 4.0 (link) · Wikimedia Commons ↗" (textContent + a safe link).
function photoCaption(caption, photo) {
  const t = LABELS[currentLanguage()];
  caption.append(`${t.photo} ${photo.credit} · ${photo.license}`);
  if (isSafeUrl(photo.source)) {
    caption.append(" · ");
    const link = document.createElement("a");
    link.href = photo.source;
    link.textContent = "Wikimedia Commons";
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    caption.appendChild(link);
  }
}

// After a story: the main card's photo under the avatar, ALWAYS with its credit, license and source.
function addPhoto(bubble, photo) {
  if (!isSafeImage(photo.url)) return;
  const figure = document.createElement("figure");
  figure.className = "answer-photo";
  const img = document.createElement("img");
  img.src = photo.url;
  img.alt = photo.alt;                     // the card's name
  img.loading = "lazy";
  const caption = document.createElement("figcaption");
  photoCaption(caption, photo);
  figure.append(img, caption);
  bubble.insertBefore(figure, bubble.querySelector(".answer-body"));
}

// Under an answer: the agent used, the city, and the sources as links ([S1] title).
function addDetails(bubble, data) {
  const t = LABELS[currentLanguage()];
  if (data.city) {
    const meta = document.createElement("div");
    meta.className = "meta";
    const names = currentLanguage() === "ar" ? CITY_NAMES.ar : CITY_NAMES.latin;
    meta.textContent = `📍 ${names[data.city] || data.city}`;
    meta.setAttribute("aria-label", `${t.city}: ${names[data.city] || data.city}`);
    bubble.appendChild(meta);
  }

  if (data.sources.length > 0) {
    const list = document.createElement("ul");
    list.className = "sources source-chips";
    list.setAttribute("aria-label", t.sources);
    for (const source of data.sources) {
      const item = document.createElement("li");
      const label = `[${source.id}] ${source.title}`;
      if (isSafeUrl(source.url)) {
        const link = document.createElement("a");
        link.href = source.url;
        link.textContent = label;
        link.target = "_blank";              // open the source in a new tab
        link.rel = "noopener noreferrer";    // the new tab cannot control this page
        item.appendChild(link);
      } else {
        item.textContent = label;
      }
      list.appendChild(item);
    }
    bubble.appendChild(list);
  }
}

// "Continue the journey": after a story, the guide's bridge sentence (French, word for word, from the
// card) and a button that PREFILLS the question about the next stop. It never sends it: the tourist
// reads it and presses Send (no API call by surprise). All texts via textContent.
function addJourney(bubble, next) {
  const t = LABELS[currentLanguage()];
  const box = document.createElement("div");
  box.className = "journey";
  const bridge = document.createElement("p");
  bridge.className = "journey-bridge";
  bridge.lang = "fr";                      // the bridge is the card's French text
  bridge.dir = "ltr";
  bridge.textContent = next.bridge;
  const button = document.createElement("button");
  button.type = "button";
  button.className = "journey-button";
  button.textContent = t.journey;
  button.setAttribute("aria-label", `${t.nextStep} ${next.name}`);
  button.addEventListener("click", () => {
    input.value = LABELS[currentLanguage()].askNext(next.name);
    input.focus();
  });
  box.append(bridge, button);
  bubble.appendChild(box);
}

// "The legend of this place": after a story, the main card's Légendes bullets, WORD FOR WORD from the card
// (French; the API sends card text only, never model text), in a collapsible <details>, labelled as a
// tradition, not an established fact, each with its own sources. All texts via textContent.
function addLegends(bubble, legends) {
  const t = LABELS[currentLanguage()];
  const box = document.createElement("details");
  box.className = "legends";
  const summary = document.createElement("summary");
  summary.textContent = t.legendTitle;
  const label = document.createElement("p");
  label.className = "legend-label";
  label.textContent = t.legendLabel;
  box.append(summary, label);
  for (const legend of legends) {
    const quote = document.createElement("blockquote");
    quote.className = "legend-text";
    quote.lang = "fr";                     // the cards are written in French
    quote.dir = "ltr";
    quote.textContent = legend.text;
    box.appendChild(quote);
    const refs = document.createElement("p");
    refs.className = "legend-sources";
    legend.sources.forEach((source, i) => {
      if (i) refs.append(" · ");
      if (isSafeUrl(source.url)) {
        const link = document.createElement("a");
        link.href = source.url;
        link.textContent = source.title;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        refs.appendChild(link);
      } else {
        refs.append(source.title);
      }
    });
    box.appendChild(refs);
  }
  bubble.appendChild(box);
}

// Under each answer: 1-5 stars + optional comment -> POST /feedback {question_id, rating, comment}.
// Clicking a star only selects it; the "send" button sends. After success the widget is replaced by a
// "thanks" line. All texts via textContent.
function addRating(bubble, questionId, onRated) {
  const t = LABELS[currentLanguage()];
  const box = document.createElement("div");
  box.className = "rating";

  const prompt = document.createElement("div");
  prompt.className = "rating-prompt";
  prompt.textContent = t.rate;
  box.appendChild(prompt);

  const stars = document.createElement("div");
  stars.className = "stars";
  stars.setAttribute("role", "radiogroup");
  stars.setAttribute("aria-label", t.rate);
  let rating = 0;
  const buttons = [];
  for (let value = 1; value <= 5; value++) {
    const star = document.createElement("button");
    star.type = "button";
    star.className = "star";
    star.textContent = "★";
    star.setAttribute("role", "radio");
    star.setAttribute("aria-checked", "false");
    star.setAttribute("aria-label", `${value} ${t.star}`);
    star.addEventListener("click", () => {
      rating = value;
      buttons.forEach((b, i) => {
        b.classList.toggle("on", i < value);                  // fill the stars up to the chosen one
        b.setAttribute("aria-checked", String(i + 1 === value));
      });
      send.disabled = false;
    });
    buttons.push(star);
    stars.appendChild(star);
  }
  box.appendChild(stars);

  const comment = document.createElement("textarea");
  comment.className = "rating-comment";
  comment.rows = 2;
  comment.maxLength = 1000;                // same limit as the API (422 above it)
  comment.placeholder = t.comment;
  comment.setAttribute("aria-label", t.comment);
  box.appendChild(comment);

  const send = document.createElement("button");
  send.type = "button";
  send.className = "rating-send";
  send.textContent = t.sendRating;
  send.disabled = true;                    // enabled once a star is chosen
  box.appendChild(send);

  const status = document.createElement("div");
  status.className = "rating-status";
  box.appendChild(status);

  send.addEventListener("click", async () => {
    send.disabled = true;
    try {
      const response = await fetch(`${API_URL}/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question_id: questionId, rating, comment: comment.value.trim() || null }),
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      showThanks(box);                     // remove the stars and the comment box
      if (onRated) onRated();
    } catch (err) {
      console.error("GenAItext /feedback failed:", err);
      status.textContent = t.ratingError;
      send.disabled = false;               // let the user try again
    }
  });

  bubble.appendChild(box);
}

function showThanks(box) {
  box.replaceChildren();
  const thanks = document.createElement("div");
  thanks.className = "rating-thanks";
  thanks.textContent = LABELS[currentLanguage()].thanks;
  box.appendChild(thanks);
}

// One answer = the card (agent badge + text), then city, sources, legends, journey and rating. Used for a new
// answer AND for a stored one (restore): `stored` is the message object kept by conversations.js.
function renderBot(bubble, data, stored) {
  renderAnswer(bubble, data);
  if (data.photo) addPhoto(bubble, data.photo);
  addDetails(bubble, data);
  if (data.legends && data.legends.length) addLegends(bubble, data.legends);
  if (data.next) addJourney(bubble, data.next);
  if (!data.question_id) return;
  if (stored.rated) {
    const box = document.createElement("div");
    box.className = "rating";
    showThanks(box);
    bubble.appendChild(box);
  } else {
    addRating(bubble, data.question_id, () => { stored.rated = true; ConversationStore.save(store); });
  }
}

function showError(bubble) {
  bubble.classList.remove("thinking");
  bubble.textContent = LABELS[currentLanguage()].error;
  bubble.classList.add("error");
}

// Rebuild the current conversation from sessionStorage (data -> DOM, textContent only).
function restore() {
  messages.replaceChildren();
  const conv = store.conversations.find((c) => c.id === sessionId);
  for (const m of conv ? conv.messages : []) {
    if (m.role === "user") addMessage("user", m.text, false);
    else if (m.role === "error") showError(addMessage("bot", "", false));
    else renderBot(addMessage("bot", "", false), m.data, m);
  }
  updateWelcome();
  if (messages.lastElementChild) messages.lastElementChild.scrollIntoView({ block: "end" });
}

// ---- Conversation history (this tab only): list, switch back, delete ----
// Each conversation keeps its own session_id, so switching back to it also switches the server's memory.
function renderHistory() {
  const t = LABELS[currentLanguage()];
  historyList.replaceChildren();
  for (const conv of store.conversations) {
    const item = document.createElement("li");
    item.className = "history-row";
    const open = document.createElement("button");
    open.type = "button";
    open.className = "history-item";
    open.dir = "auto";
    open.textContent = conv.title;
    if (conv.id === sessionId) open.setAttribute("aria-current", "true");
    open.addEventListener("click", () => switchTo(conv.id));
    const del = document.createElement("button");
    del.type = "button";
    del.className = "history-delete";
    del.textContent = "🗑";
    del.setAttribute("aria-label", `${t.deleteConv} : ${conv.title}`);
    del.addEventListener("click", () => deleteConversation(conv.id));
    item.append(open, del);
    historyList.appendChild(item);
  }
  const empty = document.getElementById("history-empty");
  empty.textContent = store.conversations.length ? "" : t.historyEmpty;
}

function switchTo(id) {
  sessionId = id;
  store.current = id;
  ConversationStore.save(store);
  restore();
  renderHistory();
  closeHistory();
  input.focus();
}

function deleteConversation(id) {
  ConversationStore.remove(store, id);
  if (id === sessionId) {                  // the open conversation is deleted: start a fresh one
    sessionId = newSessionId();
    store.current = sessionId;
    restore();
  }
  ConversationStore.save(store);
  renderHistory();
  (historyList.querySelector(".history-item") || document.getElementById("new-chat")).focus();
}

// Phone drawer: ☰ opens it, ✕ / the backdrop / Escape close it; focus goes in and comes back to ☰.
function openHistory() {
  historyPanel.classList.add("open");
  historyBackdrop.hidden = false;
  historyToggle.setAttribute("aria-expanded", "true");
  document.getElementById("history-close").focus();
}
function closeHistory() {
  if (!historyPanel.classList.contains("open")) return;
  historyPanel.classList.remove("open");
  historyBackdrop.hidden = true;
  historyToggle.setAttribute("aria-expanded", "false");
  historyToggle.focus();
}
historyToggle.addEventListener("click", openHistory);
document.getElementById("history-close").addEventListener("click", closeHistory);
historyBackdrop.addEventListener("click", closeHistory);
document.addEventListener("keydown", (event) => { if (event.key === "Escape") closeHistory(); });

// Send the question to the API and show the answer. The question and the answer are stored (data only) in the
// conversation that was current when it was asked.
async function ask(question) {
  const t = LABELS[currentLanguage()];
  const conversation = sessionId;
  ConversationStore.append(store, conversation, { role: "user", text: question });
  ConversationStore.save(store);
  renderHistory();                         // a new conversation appears in the list with its first question
  addMessage("user", question);
  const pending = addMessage("bot", "");
  setThinking(pending, t.thinking);
  sendButton.disabled = true;
  try {
    const response = await fetch(`${API_URL}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, language: currentLanguage(), session_id: conversation }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = ConversationStore.cleanData(await response.json());
    if (!data) throw new Error("bad answer");
    const stored = ConversationStore.append(store, conversation, { role: "bot", data, rated: false });
    ConversationStore.save(store);
    if (conversation === sessionId) renderBot(pending, data, stored);
  } catch (err) {
    // network error, API down, or a 4xx/5xx: one friendly message, details only in the console
    console.error("GenAItext /chat failed:", err);
    ConversationStore.append(store, conversation, { role: "error" });
    ConversationStore.save(store);
    if (conversation === sessionId) showError(pending);
  } finally {
    sendButton.disabled = false;
    input.focus();
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();               // no page reload
  const question = input.value.trim();
  if (!question) return;
  input.value = "";
  ask(question);
});

// "New conversation": a new session id (the server's memory of the old one is no longer used) and an
// empty message list.
newChatButton.addEventListener("click", () => {
  sessionId = newSessionId();
  store.current = sessionId;               // listed in the history once its first question is asked
  ConversationStore.save(store);
  messages.replaceChildren();
  updateWelcome();
  renderHistory();
  closeHistory();
  input.value = "";
  input.focus();
});

// Enter sends, Shift+Enter makes a new line.
input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

// Links from the map: index.html?lang=en&q=Tell%20me%20the%20story%20of%20... -> set the language and
// PREFILL the question (not sent: the user reads it and presses Send, so no API call by surprise).
const params = new URLSearchParams(window.location.search);
if (LABELS[params.get("lang")]) languageSelect.value = params.get("lang");
if (params.get("q")) input.value = params.get("q").slice(0, 1000);   // same limit as the API

languageSelect.addEventListener("change", applyLanguage);
buildExamples();
buildCityCards();
applyLanguage();
loadCityPreviews();
restore();
if (params.get("q")) input.focus();
