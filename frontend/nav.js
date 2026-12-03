// GenAItext page navigation, shared by the 3 pages (chat, map, legends). Plain JavaScript, no library.
// It draws, inside <nav id="tabbar">, one tab per page (Chat | Map | Route of legends) with the current one
// marked (aria-current="page"), and on the map and legends pages a "← Back" button.
// Back = history.back() when the previous page is one of ours (same origin), else the chat page: a page opened
// from a bookmark or a new tab never sends the tourist away from the site. All texts via textContent.
const GenNav = (() => {
  const LABELS = {
    fr: { chat: "Chat", map: "Carte", legends: "Route des légendes", back: "Retour", pages: "Pages du guide" },
    en: { chat: "Chat", map: "Map", legends: "Route of legends", back: "Back", pages: "Guide pages" },
    es: { chat: "Chat", map: "Mapa", legends: "Ruta de las leyendas", back: "Volver", pages: "Páginas de la guía" },
    ar: { chat: "المحادثة", map: "الخريطة", legends: "طريق الأساطير", back: "رجوع", pages: "صفحات الدليل" },
  };
  const PAGES = [["chat", "index.html", "💬"], ["map", "map.html", "🗺️"], ["legends", "legends.html", "📜"]];

  // True when the page we came from is on this same site (then history.back() stays inside the guide).
  function cameFromHere() {
    try {
      return window.history.length > 1 && document.referrer !== ""
        && new URL(document.referrer).origin === window.location.origin;
    } catch {
      return false;
    }
  }

  // current = "chat" | "map" | "legends"; lang = the page's UI language (fr / en / es / ar).
  function render(current, lang) {
    const t = LABELS[lang] || LABELS.fr;
    const bar = document.getElementById("tabbar");
    if (!bar) return;
    bar.setAttribute("aria-label", t.pages);
    bar.replaceChildren();
    if (current !== "chat") {
      const back = document.createElement("button");
      back.type = "button";
      back.id = "back";
      back.className = "back-button";
      // "back" points to where the reader came from: left in LTR, right in RTL (Arabic)
      back.textContent = `${lang === "ar" ? "→" : "←"} ${t.back}`;
      back.addEventListener("click", () => {
        if (cameFromHere()) window.history.back();
        else window.location.href = `index.html?lang=${encodeURIComponent(lang)}`;
      });
      bar.appendChild(back);
    }
    const list = document.createElement("ul");
    list.className = "tabs";
    for (const [id, file, icon] of PAGES) {
      const item = document.createElement("li");
      const link = document.createElement("a");
      link.className = "tab";
      link.href = `${file}?lang=${encodeURIComponent(lang)}`;
      const mark = document.createElement("span");
      mark.setAttribute("aria-hidden", "true");      // the icon is decoration; the word is the name
      mark.textContent = icon;
      link.append(mark, ` ${t[id]}`);
      if (id === current) {
        link.setAttribute("aria-current", "page");
        link.classList.add("active");
      }
      item.appendChild(link);
      list.appendChild(item);
    }
    bar.appendChild(list);
  }

  return { render, LABELS };
})();
