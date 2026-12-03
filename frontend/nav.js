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

  // The guide's emblem, drawn for this project (no image file, no font): an 8-pointed star made of two
  // overlapping squares, one turned 45°, inside a blue circle, with a sand centre. Built with SVG DOM calls
  // (createElementNS + setAttribute), never an HTML string. Decorative: hidden from screen readers.
  const SVG = "http://www.w3.org/2000/svg";
  function shape(tag, attrs) {
    const el = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    return el;
  }
  function emblem(size = 40) {
    const svg = shape("svg", { viewBox: "0 0 100 100", width: size, height: size, class: "emblem",
                               "aria-hidden": "true", focusable: "false" });
    svg.append(
      shape("circle", { cx: 50, cy: 50, r: 48, fill: "#123e5c" }),
      shape("circle", { cx: 50, cy: 50, r: 44, fill: "none", stroke: "#e3a21a", "stroke-width": 2 }),
      shape("rect", { x: 24, y: 24, width: 52, height: 52, fill: "#e3a21a", stroke: "#a8471f", "stroke-width": 3 }),
      shape("rect", { x: 24, y: 24, width: 52, height: 52, fill: "#e3a21a", stroke: "#a8471f", "stroke-width": 3,
                      transform: "rotate(45 50 50)" }),
      // a second, smaller star inside (same construction), then the centre
      shape("rect", { x: 37, y: 37, width: 26, height: 26, fill: "#1f5f8b" }),
      shape("rect", { x: 37, y: 37, width: 26, height: 26, fill: "#1f5f8b", transform: "rotate(45 50 50)" }),
      shape("circle", { cx: 50, cy: 50, r: 8, fill: "#f7f0e3" }),
    );
    return svg;
  }

  // The emblem before the site name, once per page.
  function brandEmblem() {
    const brand = document.querySelector(".brand");
    if (!brand || brand.querySelector(".emblem")) return;
    brand.prepend(emblem(52));
  }

  // current = "chat" | "map" | "legends"; lang = the page's UI language (fr / en / es / ar).
  function render(current, lang) {
    const t = LABELS[lang] || LABELS.fr;
    brandEmblem();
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

  return { render, emblem, LABELS };
})();
