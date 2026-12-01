#!/usr/bin/env python3
"""Board issue #13 proof harness: the act-now Add-to-calendar popup.

Runs headless Chromium (Playwright) against a locally served build of docs/ and
records every assertion to behavior-proof.json plus screenshots:

  open-412.png / open-1440.png     the popup open, button pressed
  closed-412.png / closed-1440.png after a click outside the popup
  escape-1440.png                  after Escape, focus back on the summary
  close-button-1440.png            after the [X] control closes it

Usage: /Users/cristos/.local/share/uv/tools/playwright/bin/python harness.py
"""
import http.server
import json
import os
import socketserver
import threading
import urllib.parse

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DOCS = os.path.join(ROOT, "docs")
PORT = 8931


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DOCS, **kwargs)

    def log_message(self, *args):
        pass


def serve():
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
    httpd = serve()
    url = f"http://127.0.0.1:{PORT}/act-now.html"
    proof = {"url": url, "page": "docs/act-now.html", "assertions": {}}
    shots = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(url, wait_until="networkidle")

        summary = page.locator(".cal-add summary")
        menu = page.locator(".cal-add__menu")

        cdp = page.context.new_cdp_session(page)
        cdp.send("Accessibility.enable")

        def ax_state():
            """The summary's platform accessibility state (native details)."""
            obj = cdp.send(
                "Runtime.evaluate",
                {"expression": "document.querySelector('.cal-add summary')"},
            )["result"]["objectId"]
            node = cdp.send(
                "Accessibility.getPartialAXTree", {"objectId": obj, "fetchRelatives": False}
            )["nodes"][0]
            props = {p["name"]: p["value"]["value"] for p in node.get("properties", [])}
            return {
                "role": node["role"]["value"],
                "name": node.get("name", {}).get("value"),
                "expanded": props.get("expanded"),
            }

        def state():
            return page.evaluate(
                """() => {
                    const d = document.querySelector('.cal-add');
                    const s = d.querySelector('summary');
                    return {
                        open: d.open,
                        menuVisible: getComputedStyle(d.querySelector('.cal-add__menu')).display !== 'none',
                        ariaExpandedAttr: s.getAttribute('aria-expanded'),
                        ariaControlsAttr: s.getAttribute('aria-controls'),
                        focused: document.activeElement === s,
                    };
                }"""
            )

        # 1. button toggles open; native details exposes expanded to assistive tech
        summary.click()
        page.wait_for_timeout(150)
        s_open = state()
        ax_open = ax_state()
        proof["assertions"]["opens_on_button_click"] = s_open["open"] is True and s_open["menuVisible"] is True
        proof["assertions"]["aria_state_expanded_when_open"] = (
            ax_open["role"] == "DisclosureTriangle" and ax_open["expanded"] is True
        )
        proof["ax_state_open"] = ax_open
        proof["attributes_open"] = {
            "role": ax_open["role"],
            "aria-expanded-attribute": s_open["ariaExpandedAttr"],
            "aria-controls-attribute": s_open["ariaControlsAttr"],
        }
        shots.append(("open-1440.png", page.screenshot(path=os.path.join(HERE, "open-1440.png"))))

        # 2. click outside closes it
        page.locator("h1").first.click()
        page.wait_for_timeout(150)
        s_closed = state()
        ax_closed = ax_state()
        proof["assertions"]["closes_on_outside_click"] = s_closed["open"] is False
        proof["assertions"]["aria_state_collapsed_when_closed"] = ax_closed["expanded"] is False
        proof["ax_state_closed"] = ax_closed
        proof["assertions"]["menu_hidden_when_closed"] = s_closed["menuVisible"] is False
        shots.append(("closed-1440.png", page.screenshot(path=os.path.join(HERE, "closed-1440.png"))))

        # 3. second button click re-opens, a third click closes (toggle intact)
        summary.click()
        page.wait_for_timeout(100)
        reopened = state()["open"]
        summary.click()
        page.wait_for_timeout(100)
        reclosed = state()["open"]
        proof["assertions"]["button_still_toggles_open"] = reopened is True
        proof["assertions"]["button_still_toggles_closed"] = reclosed is False

        # 4. Escape closes and returns focus to the summary
        summary.click()
        page.wait_for_timeout(100)
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)
        esc = state()
        proof["assertions"]["closes_on_escape"] = esc["open"] is False
        proof["assertions"]["escape_returns_focus_to_summary"] = esc["focused"] is True
        shots.append(("escape-1440.png", page.screenshot(path=os.path.join(HERE, "escape-1440.png"))))

        # 5. the [X] control closes it too
        summary.click()
        page.wait_for_timeout(100)
        page.locator(".cal-add__close").click()
        page.wait_for_timeout(150)
        proof["assertions"]["closes_on_close_button"] = state()["open"] is False
        shots.append(("close-button-1440.png", page.screenshot(path=os.path.join(HERE, "close-button-1440.png"))))

        # 6. a click inside the menu does NOT close it (controls keep working)
        summary.click()
        page.wait_for_timeout(100)
        page.locator(".cal-add__other code").click()
        page.wait_for_timeout(150)
        proof["assertions"]["inside_click_keeps_popup_open"] = state()["open"] is True

        # 7. the ICS link still navigates/downloads (not swallowed)
        if not page.evaluate("() => document.querySelector('.cal-add').open"):
            summary.click()
            page.wait_for_timeout(100)
        with page.expect_download() as download_info:
            page.locator(".cal-add__menu a", has_text="Apple / download .ics").click()
        download = download_info.value
        proof["assertions"]["ics_link_downloads"] = download.suggested_filename.endswith(".ics")
        proof["download_filename"] = download.suggested_filename

        # 8. the Google Calendar link keeps its target and opens a new tab
        gcal = page.locator(".cal-add__menu a", has_text="Google Calendar")
        proof["assertions"]["gcal_link_opens_new_tab"] = gcal.get_attribute("target") == "_blank"
        gcal_href = gcal.get_attribute("href")
        proof["gcal_href_prefix"] = gcal_href.split("?")[0]
        with page.expect_popup() as popup_info:
            gcal.click()
        popup = popup_info.value
        page.wait_for_timeout(600)
        proof["gcal_popup_url"] = popup.url.split("?")[0]
        proof["assertions"]["gcal_link_opens_a_tab"] = popup.url.startswith("https://")
        proof["assertions"]["gcal_link_not_swallowed_by_close_handler"] = (
            "calendar.google.com" in gcal_href
        )
        popup.close()

        close_page = page
        # 9. narrow viewport: same behaviour at 412
        page412 = browser.new_page(viewport={"width": 412, "height": 900})
        page412.goto(url, wait_until="networkidle")
        page412.locator(".cal-add summary").click()
        page412.wait_for_timeout(150)
        page412.screenshot(path=os.path.join(HERE, "open-412.png"))
        proof["assertions"]["opens_at_412"] = page412.evaluate("() => document.querySelector('.cal-add').open")
        page412.locator("h1").first.click()
        page412.wait_for_timeout(150)
        page412.screenshot(path=os.path.join(HERE, "closed-412.png"))
        proof["assertions"]["closes_on_outside_click_at_412"] = (
            page412.evaluate("() => document.querySelector('.cal-add').open") is False
        )
        page412.close()

        browser.close()

    httpd.shutdown()
    proof["assertions"]["all_pass"] = all(proof["assertions"].values())
    proof["captures"] = [name for name, _ in shots] + ["open-412.png", "closed-412.png"]
    with open(os.path.join(HERE, "behavior-proof.json"), "w", encoding="utf-8") as fh:
        json.dump(proof, fh, indent=2)
        fh.write("\n")
    print(json.dumps(proof, indent=2))
    raise SystemExit(0 if proof["assertions"]["all_pass"] else 1)


if __name__ == "__main__":
    main()
