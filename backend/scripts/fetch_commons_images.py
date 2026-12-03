"""Find ONE free photo per card on Wikimedia Commons (session 9, 2026-12-03). No Groq call.

For every card WITHOUT an `image`:
  1. search Commons files (namespace 6) with the card's name + city (several phrasings, best first);
  2. keep only bitmap photos whose license, read from the API's extmetadata (LicenseShortName), is
     CC0, Public domain, CC BY or CC BY-SA (any version); anything else (NC, ND, GFDL only, fair use...) is skipped;
  3. score the candidates: words of the monument's name found in the file title / description (required),
     the city named, a photo of the place (titles that suggest a person or a close-up are skipped), width >= 800;
  4. download the 800 px wide thumbnail to data/images/<city>/<card-id>.jpg and add to the card's front matter
     ONLY: image, image_credit ("Author, via Wikimedia Commons"), image_license ("<short name> (<link>)"),
     image_source (the Commons file page URL). No other line of the card changes.
Cards with no acceptable photo are listed and left without image. Every choice must be checked BY HAND
(docs/figures/image_review.html): a search can return a photo of the wrong place.

Run from genaitext\\backend:
    python -m scripts.fetch_commons_images            # dry run: prints the choice per card, writes nothing
    python -m scripts.fetch_commons_images --apply    # downloads + edits the front matter
Wikimedia requires a contact in the User-Agent: set it first (PowerShell):  $env:COMMONS_CONTACT = "<url or email>"
"""
import argparse
import html
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

import httpx

from app.kb.loader import load_cards

ROOT = Path(__file__).resolve().parents[2]
KB = ROOT / "data" / "knowledge_base"
IMAGES = ROOT / "data" / "images"
API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia's robot policy refuses automated requests whose User-Agent has no contact (HTTP 403). The contact
# (an email or a public page) is given by the person running the script in COMMONS_CONTACT, never stored here.
UA_NAME = "heritage-guide-image-check/1.0"
CITY_WORDS = {"tangier": ["Tangier", "Tanger"], "chefchaouen": ["Chefchaouen"], "fes": ["Fes", "Fez", "Fès"],
              "rabat-sale": ["Rabat", "Salé"], "el-jadida": ["El Jadida", "Mazagan"],
              "marrakech": ["Marrakech", "Marrakesh"]}
STOP = {"de", "du", "des", "la", "le", "les", "et", "d", "l", "of", "the", "el", "al", "a", "en", "sur", "au",
        "son", "sa", "ses", "et"}
PEOPLE = re.compile(r"portrait|selfie|people|woman|women|\bman\b|\bmen\b|girl|boy|child|wedding|tourist|close.?up|"
                    r"detail|interior of a shop|vendor|seller|musician|dancer", re.I)
LICENSE_OK = re.compile(r"^(cc0|public domain|pd\b.*|cc[ -]by(-sa)?( \d(\.\d)?)?( [a-z]+)?)$", re.I)


def fold(text: str) -> str:
    """lowercase, no accents, letters and digits only."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def strip_html(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def name_words(name: str) -> list[str]:
    return [w for w in fold(name.replace("(", " ").replace(")", " ")).split() if len(w) > 2 and w not in STOP]


def queries(meta) -> list[str]:
    short = meta.name.split("(")[0].strip()
    inner = re.findall(r"\(([^)]*)\)", meta.name)
    city = CITY_WORDS[meta.city][0]
    out = [f"{short} {city}"]
    out += [f"{i} {city}" for i in inner]
    out += [short, meta.name]
    # Commons search needs EVERY word of the query, so long names ("Cap Spartel et son phare") find nothing:
    # also try the name's first two key words, with and without the city
    key = " ".join(name_words(meta.name)[:2])
    out += [f"{key} {city}", key]
    return list(dict.fromkeys(out))


def search(client: httpx.Client, query: str) -> list[dict]:
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 20,
              "gsrsearch": f"{query} filetype:bitmap", "prop": "imageinfo",
              "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 800}
    for attempt in range(3):
        r = client.get(API, params=params)
        if r.status_code == 429:
            time.sleep(5 * (attempt + 1))
            continue
        r.raise_for_status()
        pages = r.json().get("query", {}).get("pages", {})
        return sorted(pages.values(), key=lambda p: p.get("index", 99))
    return []


def candidate(page: dict, meta) -> dict | None:
    info = (page.get("imageinfo") or [{}])[0]
    ext = info.get("extmetadata", {})
    get = lambda k: strip_html(ext.get(k, {}).get("value", ""))
    lic = get("LicenseShortName")
    if not LICENSE_OK.match(lic) or re.search(r"\bnc\b|\bnd\b", lic, re.I):
        return None
    if info.get("mime") != "image/jpeg":          # saved as .jpg: photos only
        return None
    title = page["title"]
    text = fold(f"{title} {get('ImageDescription')} {get('ObjectName')}")
    if PEOPLE.search(title) or PEOPLE.search(get("ImageDescription")[:300]):
        return None
    words = name_words(meta.name)
    hits = sum(1 for w in words if re.search(rf"\b{w}\b", text))
    if hits == 0:
        return None
    city_hit = any(fold(c) in text for c in CITY_WORDS[meta.city])
    # the right place: the file names the city, or it names EVERY key word of the monument
    # (rule added after the first dry run, where "Pont de Dieu" matched a hospital in France)
    if not city_hit and hits < len(words):
        return None
    width = info.get("width", 0)
    score = hits / max(len(words), 1) * 10 + (3 if city_hit else 0) + (1 if width >= 800 else -5) - page.get("index", 0) * 0.05
    artist = get("Artist") or get("Credit") or "Unknown author"
    return {"title": title, "score": round(score, 2), "hits": f"{hits}/{len(words)}", "city": city_hit,
            "license": lic, "license_url": ext.get("LicenseUrl", {}).get("value", ""), "artist": artist[:120],
            "thumb": info.get("thumburl") or info.get("url"), "page": info.get("descriptionurl"), "width": width}


def choose(client: httpx.Client, meta) -> dict | None:
    best = None
    for q in queries(meta):
        for page in search(client, q):
            c = candidate(page, meta)
            if c and (best is None or c["score"] > best["score"]):
                best = c
        time.sleep(0.5)                       # polite pacing
        if best and best["score"] >= 12:     # a confident match: stop searching
            break
    return best


def yaml_str(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)   # a JSON string is a valid YAML double-quoted string


def write_front_matter(path: Path, card_id: str, c: dict) -> None:
    text = path.read_text(encoding="utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(newline)
    assert lines[0] == "---" and not any(l.startswith("image:") for l in lines)
    i = next(n for n, l in enumerate(lines) if l.startswith("sources:"))
    link = c["license_url"] or c["page"]
    new = [f"image: {card_id}.jpg",
           f"image_credit: {yaml_str(c['artist'] + ', via Wikimedia Commons')}",
           f"image_license: {yaml_str(c['license'] + ' (' + link + ')')}",
           f"image_source: {yaml_str(c['page'])}"]
    path.write_text(newline.join(lines[:i] + new + lines[i:]), encoding="utf-8", newline="")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="download and edit the cards (default: dry run)")
    args = parser.parse_args()
    cards, errors = load_cards()
    if errors:
        sys.exit(f"loader errors: {errors}")
    todo = [c for c in cards if not c.meta.image]
    print(f"{len(cards)} cards, {len(todo)} without image")
    found, missing = [], []
    contact = os.environ.get("COMMONS_CONTACT", "").strip()
    if not contact:
        sys.exit("set COMMONS_CONTACT (an email or a public page URL): Wikimedia refuses a User-Agent without contact")
    headers = {"User-Agent": f"{UA_NAME} ({contact}) httpx/{httpx.__version__}"}
    with httpx.Client(headers=headers, timeout=30, follow_redirects=True) as client:
        for card in todo:
            m = card.meta
            c = choose(client, m)
            if not c:
                missing.append(m.id)
                print(f"NONE  {m.city}/{m.id}")
                continue
            found.append((card, c))
            print(f"OK    {m.city}/{m.id}: {c['title']} | {c['license']} | {c['artist'][:40]} | score {c['score']} hits {c['hits']} city {c['city']}")
            if args.apply:
                target = IMAGES / m.city / f"{m.id}.jpg"
                target.parent.mkdir(parents=True, exist_ok=True)
                r = client.get(c["thumb"])
                r.raise_for_status()
                if not r.headers.get("content-type", "").startswith("image/"):
                    sys.exit(f"not an image for {m.id}")
                target.write_bytes(r.content)
                write_front_matter(KB / m.city / f"{m.id}.md", m.id, c)
                time.sleep(0.5)
    print(f"\n{len(found)} found, {len(missing)} without an acceptable photo: {missing}")
    report = ROOT / "data" / "logs" / "commons_choices.json"
    report.write_text(json.dumps([{"id": card.meta.id, **c} for card, c in found] + [{"id": i, "missing": True} for i in missing],
                                 ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"choices written to {report.relative_to(ROOT)} (not committed)")


if __name__ == "__main__":
    main()
