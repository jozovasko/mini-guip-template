#!/usr/bin/env python3
"""Lokálny admin mostík pre Mini g-UIP (Zero-Dependency Python 3)."""
import json
import os
import re
import subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = BASE_DIR / "scripts"
PREKLADY_DIR = BASE_DIR / "dist" / "preklady"
PORT = int(os.environ.get("UIP_ADMIN_PORT", "8787"))


def extract_doc_id(raw: str) -> str:
    raw = raw.strip()
    m = re.search(r"/document/d/([a-zA-Z0-9_-]+)", raw)
    return m.group(1) if m else raw


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return s[:60] or "clanok"


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send_json(200, {"ok": True})

    def do_GET(self):
        if self.path == "/api/status":
            count = len(list(PREKLADY_DIR.glob("*.html"))) if PREKLADY_DIR.exists() else 0
            return self._send_json(200, {"ok": True, "preklady_html": count, "base": str(BASE_DIR)})
        return self._send_json(404, {"ok": False, "error": "Neznámy endpoint"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        try:
            data = json.loads(raw)
        except Exception:
            return self._send_json(400, {"ok": False, "error": "Neplatný JSON"})

        if self.path == "/api/translate":
            doc_id = extract_doc_id(data.get("doc_url", ""))
            title = (data.get("title") or "Preložený článok").strip()
            filename = (data.get("filename") or "").strip() or f"{slugify(title)}.html"
            if not filename.endswith(".html"):
                filename += ".html"
            if not doc_id:
                return self._send_json(400, {"ok": False, "error": "Chýba URL alebo ID dokumentu"})

            out_path = PREKLADY_DIR / filename
            cmd = [
                "python3",
                str(SCRIPTS_DIR / "doc_to_bilingual_html.py"),
                "--doc-id", doc_id,
                "--shared-assets",
                "--output", str(out_path),
                "--title", title,
            ]
            res = subprocess.run(cmd, cwd=str(BASE_DIR), capture_output=True, text=True)
            if res.returncode == 0 and out_path.exists():
                html_txt = out_path.read_text(encoding="utf-8")
                html_txt = html_txt.replace('href="assets/', 'href="../assets/').replace('src="assets/', 'src="../assets/')
                out_path.write_text(html_txt, encoding="utf-8")
                subprocess.run(["python3", str(SCRIPTS_DIR / "build_indexes.py")], cwd=str(BASE_DIR))
            return self._send_json(200 if res.returncode == 0 else 500, {
                "ok": res.returncode == 0,
                "output": str(out_path),
                "stdout": res.stdout,
                "stderr": res.stderr,
            })

        if self.path == "/api/reindex":
            res = subprocess.run(["python3", str(SCRIPTS_DIR / "build_indexes.py")], cwd=str(BASE_DIR), capture_output=True, text=True)
            return self._send_json(200 if res.returncode == 0 else 500, {
                "ok": res.returncode == 0,
                "stdout": res.stdout,
                "stderr": res.stderr,
            })

        if self.path == "/api/deploy":
            deploy_sh = BASE_DIR / "deploy_cf.sh"
            if not deploy_sh.exists():
                return self._send_json(404, {"ok": False, "error": "Chýba deploy_cf.sh"})
            res = subprocess.run(["bash", str(deploy_sh)], cwd=str(BASE_DIR), capture_output=True, text=True)
            return self._send_json(200 if res.returncode == 0 else 500, {
                "ok": res.returncode == 0,
                "stdout": res.stdout,
                "stderr": res.stderr,
            })

        return self._send_json(404, {"ok": False, "error": "Neznámy endpoint"})


if __name__ == "__main__":
    print(f"[Mini g-UIP] Lokálny admin mostík beží na http://127.0.0.1:{PORT}")
    HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
