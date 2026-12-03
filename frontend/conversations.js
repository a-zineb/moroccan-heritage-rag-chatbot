// GenAItext conversation store. Plain JavaScript, no library.
// Keeps this TAB's conversations in sessionStorage (reviewer decision 2026-12-03): the browser keeps it while the
// tab is open (so going to the map and back restores the chat) and deletes it when the tab closes. Nothing goes to
// localStorage or a cookie, and nothing is sent to the server: the server only ever sees the session_id of /chat.
// We store DATA (the question text, the API's answer fields), never HTML: the page rebuilds every message with
// textContent, so a stored value can never become markup. Everything read back is checked (shape and types),
// because sessionStorage can be edited by hand in the browser's developer tools.
const ConversationStore = (() => {
  const KEY = "genaitext.conversations.v1";
  const MAX_CONVERSATIONS = 20;            // the oldest one is dropped beyond this
  const MAX_MESSAGES = 100;                // per conversation (a guard; a real chat is much shorter)
  const ID = /^[0-9a-f]{32}$/;             // the same session id format the API accepts
  const IMAGE = /^\/images\/[a-z0-9-]+\/[a-z0-9-]+\.jpe?g$/i;   // our own photos only (served by the API)
  const TITLE_CHARS = 60;

  const isString = (v) => typeof v === "string";
  const str = (v, max = 20000) => (isString(v) ? v.slice(0, max) : "");

  // --- validation: keep only well-formed fields, drop the rest ---
  function cleanSource(s) {
    return s && isString(s.title) ? { id: str(s.id, 20), title: str(s.title, 500), url: str(s.url, 2000) } : null;
  }
  function cleanData(d) {
    if (!d || !isString(d.answer)) return null;
    const sources = Array.isArray(d.sources) ? d.sources.map(cleanSource).filter(Boolean) : [];
    const legends = Array.isArray(d.legends)
      ? d.legends.filter((l) => l && isString(l.text)).map((l) => ({
          text: str(l.text, 5000),
          sources: Array.isArray(l.sources) ? l.sources.map(cleanSource).filter(Boolean) : [],
        }))
      : [];
    const next = d.next && isString(d.next.name) && isString(d.next.bridge)
      ? { id: str(d.next.id, 100), name: str(d.next.name, 300), bridge: str(d.next.bridge, 2000) } : null;
    const p = d.photo;
    const photo = p && isString(p.url) && IMAGE.test(p.url) && isString(p.credit) && isString(p.license)
      && isString(p.source) ? { url: p.url, alt: str(p.alt, 300), credit: str(p.credit, 500),
                                license: str(p.license, 500), source: str(p.source, 2000) } : null;
    return {
      photo, answer: str(d.answer), agent: str(d.agent, 40), city: isString(d.city) ? str(d.city, 40) : null,
      sources, legends, next, question_id: isString(d.question_id) && ID.test(d.question_id) ? d.question_id : null,
    };
  }
  function cleanMessage(m) {
    if (!m) return null;
    if (m.role === "user" && isString(m.text)) return { role: "user", text: str(m.text, 1000) };
    if (m.role === "error") return { role: "error" };
    if (m.role === "bot") {
      const data = cleanData(m.data);
      return data ? { role: "bot", data, rated: m.rated === true } : null;
    }
    return null;
  }
  function cleanConversation(c) {
    if (!c || !isString(c.id) || !ID.test(c.id) || !Array.isArray(c.messages)) return null;
    const messages = c.messages.map(cleanMessage).filter(Boolean).slice(-MAX_MESSAGES);
    if (!messages.length) return null;
    return { id: c.id, title: str(c.title, TITLE_CHARS + 1), updated: Number(c.updated) || 0, messages };
  }

  // The whole state: { current: session id or null, conversations: [ {id, title, updated, messages} ] }.
  function load() {
    let raw = null;
    try {
      raw = JSON.parse(window.sessionStorage.getItem(KEY) || "null");
    } catch {
      raw = null;                          // unreadable or storage disabled: start empty
    }
    const conversations = raw && Array.isArray(raw.conversations)
      ? raw.conversations.map(cleanConversation).filter(Boolean).slice(0, MAX_CONVERSATIONS) : [];
    const current = raw && isString(raw.current) && ID.test(raw.current) ? raw.current : null;
    return { current, conversations };
  }

  // Returns false when the browser refuses (storage full or disabled): the chat still works, it just isn't kept.
  function save(state) {
    try {
      window.sessionStorage.setItem(KEY, JSON.stringify(state));
      return true;
    } catch {
      return false;
    }
  }

  // Title = the first question, shortened.
  function titleOf(question) {
    const q = question.replace(/\s+/g, " ").trim();
    return q.length > TITLE_CHARS ? `${q.slice(0, TITLE_CHARS - 1)}…` : q;
  }

  // Add a message to the conversation `id` (created on its first message), most recent conversation first;
  // beyond MAX_CONVERSATIONS the least recently used one is dropped. Returns the stored message.
  function append(state, id, message) {
    let conv = state.conversations.find((c) => c.id === id);
    if (!conv) {
      conv = { id, title: titleOf(message.role === "user" ? message.text : "…"), updated: 0, messages: [] };
      state.conversations.unshift(conv);
    }
    conv.messages.push(message);
    if (conv.messages.length > MAX_MESSAGES) conv.messages.shift();
    conv.updated = Date.now();
    state.conversations.sort((a, b) => b.updated - a.updated);
    state.conversations = state.conversations.slice(0, MAX_CONVERSATIONS);
    return message;
  }

  function remove(state, id) {
    state.conversations = state.conversations.filter((c) => c.id !== id);
    if (state.current === id) state.current = null;
  }

  return { load, save, append, remove, cleanData, titleOf, KEY, MAX_CONVERSATIONS, IMAGE };
})();
