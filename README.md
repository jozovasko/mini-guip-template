# Mini g-UIP Template

Prenosná, bezdatabázová šablóna statického portálu a prekladového rozcestníka (**oddelenie Formy od Obsahu**).
Postavená na štandardnej knižnici Python 3 + čisté HTML/CSS/JS.

## Rýchly štart

1. Skopírujte šablónu (tlačidlo **Use this template** na GitHube alebo `git clone`).
2. Skopírujte `site_config.example.json` na `site_config.json` a upravte názov, farbu, položky menu a cesty.
3. Pripravte vlastný obsah v priečinku `content/` (vzor nájdete v `content_example/slovnik_export.csv`).
4. Vygenerujte indexy: `python3 scripts/build_indexes.py`
5. Pre lokálnu obsluhu spustite `python3 scripts/local_uip_server.py` a otvorte `admin/mini_uip.html`.

## Bezpečnosť

- Súbory `.env`, `.env.cf`, `site_config.json`, `wrangler.toml`, `content/` a `dist/` sú vylúčené cez `.gitignore`.
