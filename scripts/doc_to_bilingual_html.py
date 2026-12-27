#!/usr/bin/env python3
"""
Mini g-UIP modul: Google Doc (alebo .txt) -> dvojjazyčné SK/CZ HTML
s vysvetlivkami cudzích výrazov podľa slovnik_komplet_v3.csv.
Nulové externé závislosti — iba štandardná knižnica Python 3.
"""

import argparse
import csv
import html
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

DOC_ID = "1gUjkGXWNZNTQU0qdH2zXSwLxQU6b2a1o7G06AEMykF0"
DEFAULT_SLOVNIK = Path(__file__).resolve().parent.parent / "core/data/slovnik_komplet_v3.csv"


def http_get_text(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; Mini-gUIP/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_source_text(doc_id: str, local_input: Path | None) -> str:
    if local_input and local_input.exists():
        return local_input.read_text(encoding="utf-8-sig")

    export_url = f"https://docs.google.com/document/d/{doc_id}/export?format=txt"
    try:
        return http_get_text(export_url).lstrip("\ufeff")
    except Exception as e:
        raise RuntimeError(
            f"Nepodarilo sa stiahnuť Google Doc ({e}). "
            "Skontroluj zdieľanie ('Anyone with the link'), alebo ho stiahni ako .txt "
            "a spusti skript s parametrom --input cesta/k/suboru.txt"
        ) from e


def split_chunks(text: str, max_len: int = 1500) -> list[str]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, current = [], ""
    for p in paragraphs:
        if len(current) + len(p) + 2 <= max_len:
            current = f"{current}\n\n{p}" if current else p
        else:
            if current:
                chunks.append(current)
            current = p
    if current:
        chunks.append(current)
    return chunks


def translate_chunk_gtx(chunk: str, target_lang: str) -> str:
    url = "https://translate.googleapis.com/translate_a/single"
    body = urllib.parse.urlencode(
        {
            "client": "gtx",
            "sl": "auto",
            "tl": target_lang,
            "dt": "t",
            "q": chunk,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; Mini-gUIP/1.0)",
            "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    data = json.loads(raw)
    return "".join(part[0] for part in data[0] if part and part[0])



def detect_is_czech(text: str) -> bool:
    """Rýchla offline detekcia češtiny (bez externých knižníc)."""
    sample = text[:6000].lower()
    # Ak obsahuje veľa hebrejčiny alebo cyriliky, určite to nie je čeština
    non_latin = len(re.findall(r"[\u0590-\u05ff\u0400-\u04ff]", sample))
    if non_latin > 20:
        return False

    # Typické české znaky, ktoré sa v slovenčine ani angličtine nevyskytujú
    cs_chars = len(re.findall(r"[řěů]", sample))
    cs_words = len(re.findall(
        r"\b(protože|který|která|které|kteří|není|jsou|jsme|jste|může|můžeme|"
        r"když|více|všechno|také|jako|nebo|tedy|velmi|pouze|přesto|ještě|třeba)\b",
        sample,
    ))
    return (cs_chars >= 5 and cs_words >= 3) or cs_words >= 8


def translate_text(text: str, target_lang: str) -> str:
    parts = []
    for chunk in split_chunks(text):
        parts.append(translate_chunk_gtx(chunk, target_lang))
        time.sleep(0.25)
    return "\n\n".join(parts)


def load_glossary(csv_path: Path) -> list[dict]:
    if not csv_path.exists():
        print(f"[WARN] Slovník nenájdený: {csv_path} — HTML bude bez tooltipov.")
        return []

    terms, seen = [], set()
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            pojem = (row.get("pojem") or "").strip()
            he = (row.get("hebrejsky") or "").strip()
            kratka = (row.get("kratka_definicia_novacik") or "").strip()
            detail = (row.get("detailna_definicia_ofic") or "").strip()
            preklad = (row.get("doslovny_preklad") or "").strip()
            varianty = (row.get("varianty") or "").strip()
            if not kratka:
                kratka = detail or preklad

            if not (kratka or detail or preklad):
                continue

            candidates = [pojem]
            if varianty:
                candidates.extend(v.strip() for v in re.split(r"[;,|]", varianty) if v.strip())

            STOPWORDS = {
                "ani", "dal", "daj", "ako", "ale", "aby", "pre", "pri", "nad", "pod",
                "len", "tie", "toto", "tam", "sem", "kto", "kde", "ked", "keď", "jeho",
                "chute", "slovo", "praca", "práca", "cesta", "stav", "bod", "rok", "dni",
            }
            for c in candidates:
                key = c.lower()
                if len(c) < 4 and not re.search(r"[\u0590-\u05ff]", c):
                    continue
                if key in STOPWORDS or key in seen:
                    continue
                seen.add(key)
                terms.append(
                    {
                        "term": c,
                        "pojem": pojem or c,
                        "he": he,
                        "kratka": kratka,
                        "detail": detail,
                        "preklad": preklad,
                    }
                )

    terms.sort(key=lambda x: len(x["term"]), reverse=True)
    return terms


def annotate_html(raw_text: str, glossary: list[dict]) -> str:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", raw_text) if p.strip()]
    if glossary:
        term_map = {t["term"].lower(): t for t in glossary}
        pattern = re.compile(
            r"(?<!\w)(" + "|".join(re.escape(t["term"]) for t in glossary) + r")(?!\w)",
            re.IGNORECASE,
        )
    else:
        term_map, pattern = {}, None

    out = []
    for p in paragraphs:
        esc_p = html.escape(p)
        if pattern:
            def repl(m):
                w = m.group(0)
                info = term_map.get(w.lower())
                if not info:
                    return w
                return (
                    f'<span class="wiki-term" tabindex="0" '
                    f'data-title="{html.escape(info["pojem"], quote=True)}" '
                    f'data-he="{html.escape(info["he"], quote=True)}" '
                    f'data-short="{html.escape(info["kratka"] or info["preklad"], quote=True)}" '
                    f'data-detail="{html.escape(info["detail"], quote=True)}">{w}</span>'
                )
            esc_p = pattern.sub(repl, esc_p)
        out.append(f"<p>{esc_p.replace(chr(10), '<br>')}</p>")
    return "\n        ".join(out)



def extract_meta_table(cs_text: str, doc_id: str) -> tuple[str, str]:
    """Rozpozná sploštený metadátový blok z Google Doc exportu a vytvorí z neho HTML tabuľku."""
    lines = [l.strip() for l in cs_text.splitlines() if l.strip()]
    start_idx = next((i for i, l in enumerate(lines) if l.lower().startswith("o tomto překladu")), None)
    if start_idx is None:
        return "", cs_text

    end_idx = None
    for i in range(start_idx, min(len(lines), start_idx + 30)):
        if lines[i].lower().startswith("poznámka"):
            end_idx = i + 2 if i + 1 < len(lines) else i + 1
            break
    if end_idx is None:
        return "", cs_text

    block = lines[start_idx:end_idx]
    rows = []
    i = 0
    while i + 1 < len(block):
        rows.append((block[i], block[i + 1]))
        i += 2

    # Doplnenie riadku o nástroji použitom na preklad do češtiny
    rows.append(("Nástroj (překlad do češtiny)", "Mini g-UIP (doc_to_bilingual_html.py) · Google Translate (gtx)"))

    tr_html = "".join(
        f'<tr><th style="text-align:left;padding:6px 10px;border:1px solid #e5e7eb;background:#faf8f4;white-space:nowrap;">{html.escape(k)}</th>'
        f'<td style="padding:6px 10px;border:1px solid #e5e7eb;">{html.escape(v)}</td></tr>'
        for k, v in rows
    )
    table_html = (
        '<table class="meta-table" style="width:100%;border-collapse:collapse;margin-bottom:20px;font-size:0.9rem;">'
        + tr_html + '</table>'
    )

    # Zvyšok textu bez duplicitného metadátového bloku
    remaining = "\n\n".join(lines[:start_idx] + lines[end_idx:])
    return table_html, remaining


def build_html(title: str, sk_html: str, cs_html: str, use_shared_assets: bool, doc_id: str = '', meta_table_html: str = '') -> str:
    shared_css = '<link rel="stylesheet" href="assets/style.css">' if use_shared_assets else ""
    hdr_mount = '<div id="site-header"></div>' if use_shared_assets else ""
    hdr_js = '<script src="assets/header.js"></script>' if use_shared_assets else ""

    return f"""<!DOCTYPE html>
<html lang="cs">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)} — SK / CZ</title>
  {shared_css}
  <style>
    .lang-bar {{ display:flex; justify-content:center; gap:8px; flex-wrap:wrap; margin:16px 0 22px; }}
    .lang-bar button {{ padding:7px 14px; border:1px solid #e5e7eb; background:#faf8f4; color:#3f3628; border-radius:4px; cursor:pointer; font-size:0.9rem; }}
    .lang-bar button.active {{ background:#c29d59; color:#fff; border-color:#c29d59; }}
    .cols {{ display:grid; grid-template-columns:1fr; gap:18px; }}
    .cols.both {{ grid-template-columns:repeat(auto-fit, minmax(300px, 1fr)); }}
    .hidden {{ display:none; }}
    .wiki-term {{ border-bottom:1.5px dotted #c29d59; background:rgba(194,157,89,0.12); padding:0 2px; border-radius:2px; cursor:help; }}
    .wiki-term:hover, .wiki-term:focus {{ background:rgba(194,157,89,0.28); outline:none; }}
    #tooltip {{
      position:fixed; z-index:9999; max-width:340px; padding:12px 14px;
      background:#fff; color:#3f3628; border:1px solid #c29d59; border-top:3px solid #c29d59;
      border-radius:6px; box-shadow:0 10px 28px rgba(0,0,0,0.16);
      font-size:0.88rem; line-height:1.45; display:none; pointer-events:none;
    }}
    #tooltip .tt-head {{ display:flex; justify-content:space-between; align-items:baseline; gap:10px; margin-bottom:6px; }}
    #tooltip .tt-title {{ font-weight:700; color:#857251; }}
    #tooltip .tt-he {{ direction:rtl; font-size:1rem; }}
    #tooltip .tt-short {{ margin-bottom:6px; }}
    #tooltip .tt-detail {{ color:#6b6355; font-size:0.82rem; border-top:1px solid #e5e7eb; padding-top:6px; }}
  </style>
</head>
<body>
  {hdr_mount}
  <main class="wrap">
    <div class="hero">
      <div class="gold-bar"></div>
      <h1>{html.escape(title)}</h1>
      <p class="muted">Český překlad — přejděte myší přes zvýrazněný pojem pro vysvětlivku ze slovníku</p>
      <p class="muted" style="margin-top:6px;">Zdroj: <a href="https://docs.google.com/document/d/{doc_id}" target="_blank" rel="noopener">https://docs.google.com/document/d/{doc_id}</a></p>
    </div>

    <div class="lang-bar" style="display:none;">
      <button id="btn-sk" class="active" onclick="setMode('sk')">Slovenčina (SK)</button>
      <button id="btn-cs" onclick="setMode('cs')">Čeština (CZ)</button>
      <button id="btn-both" onclick="setMode('both')">SK + CZ vedľa seba</button>
    </div>

    <div id="grid" class="cols">
      <section id="pane-sk" class="card hidden">
        <h2>Slovenský preklad</h2>
        {sk_html}
      </section>
      <section id="pane-cs" class="card">
        <h2>Český překlad</h2>
        {meta_table_html}
        {cs_html}
      </section>
    </div>
  </main>

  <div id="tooltip" role="tooltip"></div>
  <footer>BB-MD5 · Mini g-UIP · Vysvetlivky podľa slovnik_komplet_v3.csv</footer>
  {hdr_js}
  <script>
    function setMode(mode) {{
      document.querySelectorAll('.lang-bar button').forEach(b => b.classList.remove('active'));
      document.getElementById('btn-' + mode).classList.add('active');
      const grid = document.getElementById('grid');
      const sk = document.getElementById('pane-sk');
      const cs = document.getElementById('pane-cs');
      if (mode === 'sk') {{ grid.classList.remove('both'); sk.classList.remove('hidden'); cs.classList.add('hidden'); }}
      else if (mode === 'cs') {{ grid.classList.remove('both'); sk.classList.add('hidden'); cs.classList.remove('hidden'); }}
      else {{ grid.classList.add('both'); sk.classList.remove('hidden'); cs.classList.remove('hidden'); }}
    }}

    const tt = document.getElementById('tooltip');
    function showTooltip(el, x, y) {{
      const title = el.dataset.title || '';
      const he = el.dataset.he || '';
      const shortTxt = el.dataset.short || '';
      const detail = el.dataset.detail || '';
      let h = '<div class="tt-head"><span class="tt-title">' + title + '</span>' + (he ? '<span class="tt-he">' + he + '</span>' : '') + '</div>';
      if (shortTxt) h += '<div class="tt-short">' + shortTxt + '</div>';
      // Zobrazujeme len vysvetlivku pre začiatočníkov
      tt.innerHTML = h;
      tt.style.display = 'block';
      const pad = 14, w = tt.offsetWidth, ht = tt.offsetHeight;
      let left = x + pad, top = y + pad;
      if (left + w > window.innerWidth - 10) left = Math.max(10, x - w - pad);
      if (top + ht > window.innerHeight - 10) top = Math.max(10, y - ht - pad);
      tt.style.left = left + 'px'; tt.style.top = top + 'px';
    }}
    function hideTooltip() {{ tt.style.display = 'none'; }}

    document.addEventListener('mouseover', e => {{ const el = e.target.closest('.wiki-term'); if (el) showTooltip(el, e.clientX, e.clientY); }});
    document.addEventListener('mousemove', e => {{ const el = e.target.closest('.wiki-term'); if (tt.style.display === 'block' && el) showTooltip(el, e.clientX, e.clientY); }});
    document.addEventListener('mouseout', e => {{ if (e.target.closest('.wiki-term')) hideTooltip(); }});
    document.addEventListener('click', e => {{
      const el = e.target.closest('.wiki-term');
      if (el) {{ const r = el.getBoundingClientRect(); showTooltip(el, r.left + r.width/2, r.bottom); }}
      else hideTooltip();
    }});
  </script>
</body>
</html>
"""


def main():
    p = argparse.ArgumentParser(description="Bez-závislostný SK/CZ prekladač + slovníkové tooltips pre Mini g-UIP")
    p.add_argument("--doc-id", default=DOC_ID)
    p.add_argument("--input", type=Path, default=None)
    p.add_argument("--slovnik", type=Path, default=DEFAULT_SLOVNIK)
    p.add_argument("--output", type=Path, default=Path("preklad_sk_cz.html"))
    p.add_argument("--title", default="Preložený dokument")
    p.add_argument("--shared-assets", action="store_true")
    args = p.parse_args()

    print("[1/4] Načítavam zdrojový text...")
    src = fetch_source_text(args.doc_id, args.input)

    if detect_is_czech(src):
        print("[2/4] Zistený pôvodný jazyk: Čeština (CZ) — preklad preskakujem.")
        cs_txt = src
    else:
        print("[2/4] Prekladám do češtiny (CZ, bez externých knižníc)...")
        cs_txt = translate_text(src, "cs")

    print(f"[3/4] Načítavam slovník: {args.slovnik}")
    glossary = load_glossary(args.slovnik)
    meta_table_html, cs_body_txt = extract_meta_table(cs_txt, args.doc_id)
    cs_html = annotate_html(cs_body_txt, glossary)

    print(f"[4/4] Generujem HTML: {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(build_html(args.title, "", cs_html, args.shared_assets, args.doc_id, meta_table_html), encoding="utf-8")
    print(f"[OK] Hotovo: {args.output} ({len(glossary)} kľúčov zo slovníka)")


if __name__ == "__main__":
    main()
