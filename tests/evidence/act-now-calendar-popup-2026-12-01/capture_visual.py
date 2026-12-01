#!/usr/bin/env python3
"""Board issue #13 visual review captures: act-now at five widths.

Serves a fresh local build of docs/ and crops the page-head + featured ask
section at 412/768/1024/1100/1440, plus the popup open at 412 and 1440 so the
popup's own rendering is in the reviewed set. The capture is a viewport shot
(scrolled to the top, fixed masthead/banner excluded by the clip's start) so a
fixed element can never paint into the middle of a section crop.

Writes visual/manifest.json with each capture's viewport, clip box, and
measured horizontal overflow.

Usage: /Users/cristos/.local/share/uv/tools/playwright/bin/python capture_visual.py
"""
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DOCS = os.path.join(ROOT, "docs")
OUT = os.path.join(HERE, "visual")
PORT = 8934
WIDTHS = (412, 768, 1024, 1100, 1440)
VIEWPORT_HEIGHT = 2400


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DOCS, **kwargs)

    def log_message(self, *args):
        pass


def main():
    os.makedirs(OUT, exist_ok=True)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{PORT}/act-now.html"
    manifest = {"url": url, "page": "docs/act-now.html", "captures": []}

    def rects(page):
        return page.evaluate(
            """() => {
                const head = document.querySelector('.page-head').getBoundingClientRect();
                const callout = document.querySelector('.callout--ask').getBoundingClientRect();
                const details = document.querySelector('.cal-add').getBoundingClientRect();
                const menuEl = document.querySelector('.cal-add__menu');
                const menu = menuEl.getBoundingClientRect();
                const menuShown = getComputedStyle(menuEl).display !== 'none';
                return {
                    headTop: head.top + window.scrollY,
                    calloutBottom: callout.bottom + window.scrollY,
                    menuBottom: menuShown ? menu.bottom + window.scrollY : null,
                    detailsBottom: details.bottom + window.scrollY,
                };
            }"""
        )

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width in WIDTHS:
            page = browser.new_page(viewport={"width": width, "height": VIEWPORT_HEIGHT})
            page.goto(url, wait_until="networkidle")
            r = rects(page)
            closed_clip = {
                "x": 0,
                "y": r["headTop"],
                "width": width,
                "height": r["calloutBottom"] - r["headTop"] + 8,
            }
            name = f"act-now-{width}-closed.png"
            page.screenshot(path=os.path.join(OUT, name), clip=closed_clip)
            manifest["captures"].append(
                {
                    "file": name,
                    "viewport": width,
                    "state": "popup closed",
                    "clip": closed_clip,
                    "horizontal_overflow_px": page.evaluate(
                        "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
                    ),
                }
            )
            if width in (412, 1440):
                page.locator(".cal-add summary").click()
                page.wait_for_timeout(200)
                r = rects(page)
                bottom = max(r["calloutBottom"], r["menuBottom"] or 0)
                open_clip = {
                    "x": 0,
                    "y": r["headTop"],
                    "width": width,
                    "height": bottom - r["headTop"] + 24,
                }
                open_name = f"act-now-{width}-open-popup.png"
                page.screenshot(path=os.path.join(OUT, open_name), clip=open_clip)
                manifest["captures"].append(
                    {
                        "file": open_name,
                        "viewport": width,
                        "state": "popup open",
                        "clip": open_clip,
                        "menu_bottom_beyond_callout_px": round(
                            (r["menuBottom"] or 0) - r["calloutBottom"], 2
                        ),
                        "horizontal_overflow_px": page.evaluate(
                            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
                        ),
                    }
                )
            page.close()
        browser.close()

    httpd.shutdown()
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
