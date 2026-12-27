#!/usr/bin/env python3
"""Načíta site_config.json (alebo site_config.example.json) pre Mini g-UIP."""
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_CONFIG = {
    "site_title": "Mini g-UIP",
    "site_subtitle": "Statický rozcestník a preklady bez databázy",
    "brand_badge": "GU",
    "footer_text": "Powered by Mini g-UIP",
    "accent_color": "#c29d59",
    "dictionary_csv": "content/slovnik_export.csv",
    "content_dir": "dist/preklady",
    "cloudflare_access_logout": False,
    "local_admin_enabled": True,
}


def load_site_config(base_dir: Path = BASE_DIR) -> dict:
    cfg = dict(DEFAULT_CONFIG)
    for name in ("site_config.json", "site_config.example.json"):
        p = base_dir / name
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    cfg.update(data)
                break
            except Exception:
                pass
    return cfg
