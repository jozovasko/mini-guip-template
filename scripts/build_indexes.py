#!/usr/bin/env python3
"""
Mini g-UIP: Vygeneruje:
  1. dist/assets/search_index.json  (index všetkých HTML stránok webu)
  2. dist/preklady/index.html       (dynamický zoznam článkov v dist/preklady/)
Bez externých závislostí — len štandardná knižnica Python 3.
"""

import html
import json
import re
from html.parser import HTMLParser
from pathlib import Path

from load_config import load_site_config
SITE_CONFIG = load_site_config()

BASE = Path(__file__).resolve().parent.parent
DIST = BASE / "dist"
PREKLADY = DIST / "preklady"
OUT_JSON = DIST / "assets" / "search_index.json"
OUT_INDEX = PREKLADY / "index.html"


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self._skip = False
        self.in_h1 = False
        self.in_title = False
        self.h1 = []
        self.title = []
        self.chunks = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "svg"):
            self._skip = True
        elif tag == "h1":
            self.in_h1 = True
        elif tag == "title":
            self.in_title = True

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg"):
            self._skip = False
        elif tag == "h1":
            self.in_h1 = False
        elif tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self._skip:
            return
        t = data.strip()
        if not t:
            return
        if self.in_h1:
            self.h1.append(t)
        if self.in_title:
            self.title.append(t)
        self.chunks.append(t)



def extract_preklad_meta(raw_html: str) -> tuple[str, str]:
    """Vytiahne skutočný názov a úryvok priamo z tela <section id="pane-cs">."""
    m = re.search(r'<section[^>]*id="pane-cs"[^>]*>(.*?)</section>', raw_html, flags=re.S | re.I)
    body = m.group(1) if m else raw_html

    # Odstráni nadpis <h2>Český překlad</h2> a metadátovú tabuľku
    body = re.sub(r'<h2[^>]*>.*?</h2>', '', body, flags=re.S | re.I)
    body = re.sub(r'<table[^>]*>.*?</table>', '', body, flags=re.S | re.I)

    # Vytiahne odseky <p>
    paras = []
    for pm in re.findall(r'<p[^>]*>(.*?)</p>', body, flags=re.S | re.I):
        clean = re.sub(r'<[^>]+>', '', pm)
        clean = html.unescape(clean)
        clean = re.sub(r'\s+', ' ', clean).strip()
        if clean and clean not in ('—', '-', '...'):
            paras.append(clean)

    if not paras:
        return "", ""

    # Prvý krátky riadok býva niekedy technický kód (napr. heb_o_rav_...), preskočíme ho pre titulok
    title_candidates = []
    body_start = 0
    for i, line in enumerate(paras[:5]):
        if len(line) <= 90 and not re.match(r'^heb_[a-z0-9_\-]+$', line, flags=re.I):
            title_candidates.append(line)
            body_start = i + 1
            if len(title_candidates) >= 2:
                break
        elif re.match(r'^heb_[a-z0-9_\-]+$', line, flags=re.I):
            body_start = i + 1
        else:
            break

    real_title = " — ".join(title_candidates) if title_candidates else paras[0][:90]
    rest = " ".join(paras[body_start:body_start + 3]) or " ".join(paras)
    snippet = rest[:220] + ("…" if len(rest) > 220 else "")
    return real_title, snippet


def parse_html_file(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8", errors="ignore")
    parser = TextExtractor()
    parser.feed(raw)

    title = " ".join(parser.h1).strip() or " ".join(parser.title).strip() or path.stem
    full_text = re.sub(r"\s+", " ", " ".join(parser.chunks)).strip()
    snippet = full_text[:220] + ("…" if len(full_text) > 220 else "")
    rel = path.relative_to(DIST).as_posix()

    if rel.startswith("preklady/"):
        category = "Preklad"
        real_title, real_snippet = extract_preklad_meta(raw)
        if real_title:
            title = real_title
        if real_snippet:
            snippet = real_snippet
    elif rel.startswith("dni/"):
        category = "Deň"
    else:
        category = "Stránka"

    return {
        "title": title,
        "url": rel,
        "category": category,
        "snippet": snippet,
        "text": full_text[:20000],
    }


def build_preklady_index(items: list[dict]):
    PREKLADY.mkdir(parents=True, exist_ok=True)
    rows = []
    for item in sorted(items, key=lambda x: x["url"], reverse=True):
        fname = Path(item["url"]).name
        rows.append(
            f'      <a class="card" href="{html.escape(fname)}" style="display:block;text-decoration:none;color:inherit;margin-bottom:14px;">\n'
            f'        <h2 style="margin:0 0 6px;color:#857251;">{html.escape(item["title"])}</h2>\n'
            f'        <p class="muted" style="margin:0;font-size:0.9rem;">{html.escape(item["snippet"])}</p>\n'
            f'      </a>'
        )
    list_html = "\n".join(rows) if rows else '      <div class="card"><p class="muted">Zatiaľ tu nie sú žiadne preložené články.</p></div>'

    page = f"""<!DOCTYPE html>
<html lang="sk">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Preklady — Mini g-UIP</title>
  <link rel="stylesheet" href="../assets/style.css">
</head>
<body>
  <div id="site-header"></div>
  <main class="wrap">
    <div class="hero">
      <div class="gold-bar"></div>
      <h1>Preklady</h1>
      <p class="muted">Archív preložených článkov a prednášok so slovníkovými vysvetlivkami</p>
    </div>
{list_html}
  </main>
  <footer>BB-MD5 · Mini g-UIP · Dynamický index prekladov</footer>
  <script src="../assets/header.js"></script>
</body>
</html>
"""
    OUT_INDEX.write_text(page, encoding="utf-8")


def main():
    search_items = []
    preklady_items = []

    skip_names = {"hladat.html"}
    for path in sorted(DIST.rglob("*.html")):
        rel = path.relative_to(DIST).as_posix()
        if rel.startswith("admin/") or rel.startswith("assets/"):
            continue
        if path.name in skip_names or rel == "preklady/index.html":
            continue
        item = parse_html_file(path)
        search_items.append(item)
        if rel.startswith("preklady/"):
            preklady_items.append(item)

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(search_items, ensure_ascii=False, indent=2), encoding="utf-8")
    build_preklady_index(preklady_items)
    print(f"[OK] search_index.json: {len(search_items)} stránok")
    print(f"[OK] preklady/index.html: {len(preklady_items)} prekladov")


if __name__ == "__main__":
    main()
