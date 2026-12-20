#!/usr/bin/env python3
"""Capture the event calendar surfaces at the evidence widths."""
import http.server, json, os, socketserver, threading
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DOCS = os.path.join(ROOT, "docs")
PORT = 8946
PAGES = ("index.html", "act-now.html", "calendar.html")
WIDTHS = (1440, 768, 412, 360)

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=DOCS, **kw)
    def log_message(self, *a):
        pass

socketserver.TCPServer.allow_reuse_address = True
httpd = socketserver.TCPServer(("127.0.0.1", PORT), Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{PORT}/"
captures = []
with sync_playwright() as p:
    browser = p.chromium.launch()
    for width in WIDTHS:
        page = browser.new_page(viewport={"width": width, "height": 900})
        for name in PAGES:
            page.goto(base + name, wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(200)
            out = os.path.join(HERE, f"{name.replace('.html', '')}-{width}.png")
            page.screenshot(path=out, full_page=True)
            overflow = page.evaluate("document.scrollingElement.scrollWidth > window.innerWidth + 1")
            captures.append({"page": name, "width": width, "file": os.path.basename(out), "overflow": overflow})
        page.close()
    page = browser.new_page(viewport={"width": 412, "height": 900})
    page.goto(base + "calendar.html", wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    page.locator(".cal-add summary").nth(1).click()
    page.wait_for_timeout(200)
    out = os.path.join(HERE, "calendar-popup-412.png")
    page.screenshot(path=out, full_page=False)
    captures.append({"page": "calendar.html", "width": 412, "file": os.path.basename(out), "state": "second popup open"})
    page.close()
    browser.close()
httpd.shutdown()
with open(os.path.join(HERE, "manifest.json"), "w", encoding="utf-8") as fh:
    json.dump({"date": "2026-12-19", "captures": captures}, fh, indent=2)
    fh.write("\n")
print(json.dumps(captures, indent=2))
