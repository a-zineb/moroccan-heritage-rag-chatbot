// GenAItext chat page logic. Plain JavaScript, no framework.
// Flow: the user types a question -> POST /chat -> show the answer, the agent used and the sources.

// The API address: "" = SAME ORIGIN. The page is served BY the API, so fetch("/chat") goes to the
// server that sent the page, whatever its port (8000, 8001...). No hard-coded host or port.
// Consequence: the page only works when the API serves it (not as a file:// page, not from another
// server): see frontend/README.md.
const API_URL = "";

// Interface labels per language (the answers themselves come from the guide).
const LABELS = {
  fr: { newChat: "Nouvelle conversation", journey: "Continuer le voyage →", nextStep: "Prochaine étape :", askNext: (name) => `Raconte-moi ${name}`,
        map: "Carte", legendsPage: "Route des légendes", rate: "Cette réponse vous a-t-elle aidé ?", star: "étoile(s)", comment: "Commentaire (facultatif)",
        sendRating: "Envoyer l'avis", thanks: "Merci pour votre avis !", ratingError: "Avis non envoyé. Réessayez.",
        subtitle: "Guide du patrimoine marocain", language: "Langue", send: "Envoyer",
        placeholder: "Posez une question sur une ville, un monument, une légende…",
        agent: "Agent", city: "Ville", sources: "Sources", thinking: "Le guide réfléchit…",
        legendTitle: "📜 La légende de ce lieu", legendLabel: "Tradition, pas un fait établi",
        error: "Le guide est momentanément indisponible. Réessayez dans un instant." },
  en: { newChat: "New conversation", journey: "Continue the journey →", nextStep: "Next stop:", askNext: (name) => `Tell me about ${name}`,
        map: "Map", legendsPage: "Route of legends", rate: "Was this answer helpful?", star: "star(s)", comment: "Comment (optional)",
        sendRating: "Send feedback", thanks: "Thank you for your feedback!", ratingError: "Feedback not sent. Please try again.",
        subtitle: "Guide to Moroccan heritage", language: "Language", send: "Send",
        placeholder: "Ask about a city, a monument, a legend…",
        agent: "Agent", city: "City", sources: "Sources", thinking: "The guide is thinking…",
        legendTitle: "📜 The legend of this place", legendLabel: "Tradition, not an established fact",
        error: "The guide is temporarily unavailable. Please try again in a moment." },
  es: { newChat: "Nueva conversación", journey: "Continuar el viaje →", nextStep: "Próxima etapa:", askNext: (name) => `Cuéntame sobre ${name}`,
        map: "Mapa", legendsPage: "Ruta de las leyendas", rate: "¿Te ha sido útil esta respuesta?", star: "estrella(s)", comment: "Comentario (opcional)",
        sendRating: "Enviar opinión", thanks: "¡Gracias por tu opinión!", ratingError: "Opinión no enviada. Inténtalo de nuevo.",
        subtitle: "Guía del patrimonio marroquí", language: "Idioma", send: "Enviar",
        placeholder: "Pregunta sobre una ciudad, un monumento, una leyenda…",
        agent: "Agente", city: "Ciudad", sources: "Fuentes", thinking: "La guía está pensando…",
        legendTitle: "📜 La leyenda de este lugar", legendLabel: "Tradición, no un hecho comprobado",
        error: "La guía no está disponible en este momento. Inténtalo de nuevo." },
  ar: { newChat: "محادثة جديدة", journey: "واصل الرحلة ←", nextStep: "المحطة التالية:", askNext: (name) => `احكِ لي عن ${name}`,
        map: "الخريطة", legendsPage: "طريق الأساطير", rate: "هل كانت هذه الإجابة مفيدة؟", star: "نجوم", comment: "تعليق (اختياري)",
        sendRating: "إرسال التقييم", thanks: "شكرًا على تقييمك!", ratingError: "لم يتم إرسال التقييم. حاول مرة أخرى.",
        subtitle: "دليل التراث المغربي", language: "اللغة", send: "إرسال",
        placeholder: "اسأل عن مدينة أو معلم أو أسطورة…",
        agent: "الوكيل", city: "المدينة", sources: "المصادر", thinking: "الدليل يفكر…",
        legendTitle: "📜 أسطورة هذا المكان", legendLabel: "رواية متوارثة، وليست حقيقة ثابتة",
        error: "الدليل غير متاح مؤقتًا. يرجى المحاولة بعد قليل." },
};

// Conversation memory (docs/memory_design.md): a random session id, 32 hex chars like a uuid4 without
// dashes, made when the page loads and kept ONLY in this variable (no browser storage, no cookie): reloading
// the page or pressing "New conversation" starts a new session. The server remembers, per session, only
// the last answered turn's city and card (30 min), so "And how much is the entrance?" refers to it.
// crypto.getRandomValues works on http pages too (crypto.randomUUID needs https or localhost).
function newSessionId() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;     // uuid version 4
  bytes[8] = (bytes[8] & 0x3f) | 0x80;     // uuid variant
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}
let sessionId = newSessionId();

// Page elements.
const form = document.getElementById("chat-form");
const input = document.getElementById("question");
const sendButton = document.getElementById("send");
const messages = document.getElementById("messages");
const languageSelect = document.getElementById("language");
const newChatButton = document.getElementById("new-chat");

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
  const mapLink = document.getElementById("map-link");
  mapLink.textContent = t.map;
  mapLink.href = `map.html?lang=${encodeURIComponent(lang)}`;   // the map opens in the same language
  const legendsLink = document.getElementById("legends-link");
  legendsLink.textContent = t.legendsPage;
  legendsLink.href = `legends.html?lang=${encodeURIComponent(lang)}`;
}

// Add one message bubble. textContent (never innerHTML) for any text that comes from the user or the
// API: the browser shows it as text, so it can never inject HTML or scripts into the page.
function addMessage(kind, text) {
  const div = document.createElement("div");
  div.className = `message ${kind}`;
  div.textContent = text;
  messages.appendChild(div);
  div.scrollIntoView({ behavior: "smooth", block: "end" });
  return div;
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

// Under an answer: the agent used, the city, and the sources as links ([S1] title).
function addDetails(bubble, data) {
  const t = LABELS[currentLanguage()];
  const meta = document.createElement("div");
  meta.className = "meta";
  meta.textContent = `${t.agent}: ${data.agent}` + (data.city ? ` · ${t.city}: ${data.city}` : "");
  bubble.appendChild(meta);

  if (data.sources.length > 0) {
    const list = document.createElement("ol");
    list.className = "sources";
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
function addRating(bubble, questionId) {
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
      box.replaceChildren();               // remove the stars and the comment box
      const thanks = document.createElement("div");
      thanks.className = "rating-thanks";
      thanks.textContent = t.thanks;
      box.appendChild(thanks);
    } catch (err) {
      console.error("GenAItext /feedback failed:", err);
      status.textContent = t.ratingError;
      send.disabled = false;               // let the user try again
    }
  });

  bubble.appendChild(box);
}

// Send the question to the API and show the answer.
async function ask(question) {
  const t = LABELS[currentLanguage()];
  addMessage("user", question);
  const pending = addMessage("bot", t.thinking);
  sendButton.disabled = true;
  try {
    const response = await fetch(`${API_URL}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, language: currentLanguage(), session_id: sessionId }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    pending.textContent = data.answer;
    addDetails(pending, data);
    if (data.legends && data.legends.length) addLegends(pending, data.legends);
    if (data.next) addJourney(pending, data.next);
    if (data.question_id) addRating(pending, data.question_id);
  } catch (err) {
    // network error, API down, or a 4xx/5xx: one friendly message, details only in the console
    console.error("GenAItext /chat failed:", err);
    pending.textContent = t.error;
    pending.classList.add("error");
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
  messages.replaceChildren();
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
applyLanguage();
if (params.get("q")) input.focus();
