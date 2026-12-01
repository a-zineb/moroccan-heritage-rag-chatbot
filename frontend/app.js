// GenAItext chat page logic. Plain JavaScript, no framework.
// Flow: the user types a question -> POST /chat -> show the answer, the agent used and the sources.

// The API address. The page is normally served BY the API (http://localhost:8000/), so this is the
// same origin. CORS on the API only allows localhost pages, so opening index.html as a file:// page
// does not work (its origin is "null"): see frontend/README.md.
const API_URL = "http://localhost:8000";

// Interface labels per language (the answers themselves come from the guide).
const LABELS = {
  fr: { subtitle: "Guide du patrimoine marocain", language: "Langue", send: "Envoyer",
        placeholder: "Posez une question sur une ville, un monument, une légende…",
        agent: "Agent", city: "Ville", sources: "Sources", thinking: "Le guide réfléchit…",
        error: "Le guide est momentanément indisponible. Réessayez dans un instant." },
  en: { subtitle: "Guide to Moroccan heritage", language: "Language", send: "Send",
        placeholder: "Ask about a city, a monument, a legend…",
        agent: "Agent", city: "City", sources: "Sources", thinking: "The guide is thinking…",
        error: "The guide is temporarily unavailable. Please try again in a moment." },
  es: { subtitle: "Guía del patrimonio marroquí", language: "Idioma", send: "Enviar",
        placeholder: "Pregunta sobre una ciudad, un monumento, una leyenda…",
        agent: "Agente", city: "Ciudad", sources: "Fuentes", thinking: "La guía está pensando…",
        error: "La guía no está disponible en este momento. Inténtalo de nuevo." },
  ar: { subtitle: "دليل التراث المغربي", language: "اللغة", send: "إرسال",
        placeholder: "اسأل عن مدينة أو معلم أو أسطورة…",
        agent: "الوكيل", city: "المدينة", sources: "المصادر", thinking: "الدليل يفكر…",
        error: "الدليل غير متاح مؤقتًا. يرجى المحاولة بعد قليل." },
};

// Page elements.
const form = document.getElementById("chat-form");
const input = document.getElementById("question");
const sendButton = document.getElementById("send");
const messages = document.getElementById("messages");
const languageSelect = document.getElementById("language");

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
  input.placeholder = t.placeholder;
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
      body: JSON.stringify({ question, language: currentLanguage() }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    pending.textContent = data.answer;
    addDetails(pending, data);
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

// Enter sends, Shift+Enter makes a new line.
input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

languageSelect.addEventListener("change", applyLanguage);
applyLanguage();
