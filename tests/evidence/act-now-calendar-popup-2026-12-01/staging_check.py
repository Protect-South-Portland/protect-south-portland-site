#!/usr/bin/env python3
"""Board issue #13 staging verification: the live fork serve, headless Chromium.

Sets the row-42 review-gate cookie from PSP_STAGING_PASSPHRASE (workspace .env
fallback), opens https://staging.protectsouthportland.org/act-now.html, and
re-runs the close-behavior assertions against the served bytes. Also reads
/staging-manifest.json so the proof names the head the serve was built from.

Usage: /Users/cristos/.local/share/uv/tools/playwright/bin/python staging_check.py
"""
import hashlib
import json
import os
import re

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ENV = "/Users/cristos/Documents/projects/protect-south-portland/.env"
BASE = "https://staging.protectsouthportland.org"
HOST = "staging.protectsouthportland.org"


def passphrase():
    value = os.environ.get("PSP_STAGING_PASSPHRASE")
    if value:
        return value
    with open(ENV, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line.startswith("PSP_STAGING_PASSPHRASE="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("PSP_STAGING_PASSPHRASE not set and not found in " + ENV)


def main():
    digest = hashlib.sha256(passphrase().encode("utf-8")).hexdigest()
    proof = {"url": BASE + "/act-now.html", "assertions": {}}

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1440, "height": 1000})
        context.add_cookies(
            [{"name": "psp_staging", "value": digest, "domain": HOST,
              "path": "/", "secure": True, "sameSite": "Lax"}]
        )
        page = context.new_page()
        page.goto(BASE + "/act-now.html", wait_until="networkidle")
        page.wait_for_timeout(300)

        proof["assertions"]["review_gate_revealed"] = not page.evaluate(
            "() => document.documentElement.className.includes('staging-gate')"
        )
        proof["staging_bar_present"] = page.locator(".staging-bar").count() > 0

        manifest = page.evaluate(
            "async () => (await fetch('/staging-manifest.json', {cache: 'no-store'})).json()"
        )
        proof["serve_manifest"] = manifest

        summary = page.locator(".cal-add summary")
        summary.click()
        page.wait_for_timeout(200)
        proof["assertions"]["opens_on_button_click"] = page.evaluate(
            "() => document.querySelector('.cal-add').open"
        )
        page.screenshot(path=os.path.join(HERE, "staging-open-1440.png"))
        page.locator("h1").first.click()
        page.wait_for_timeout(200)
        proof["assertions"]["closes_on_outside_click"] = (
            page.evaluate("() => document.querySelector('.cal-add').open") is False
        )
        page.screenshot(path=os.path.join(HERE, "staging-closed-1440.png"))

        summary.click()
        page.wait_for_timeout(150)
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        proof["assertions"]["closes_on_escape"] = (
            page.evaluate("() => document.querySelector('.cal-add').open") is False
        )
        proof["assertions"]["escape_returns_focus_to_summary"] = page.evaluate(
            "() => document.activeElement === document.querySelector('.cal-add summary')"
        )

        summary.click()
        page.wait_for_timeout(150)
        page.locator(".cal-add__close").click()
        page.wait_for_timeout(200)
        proof["assertions"]["closes_on_close_button"] = (
            page.evaluate("() => document.querySelector('.cal-add').open") is False
        )

        # narrow viewport against the live serve
        page.set_viewport_size({"width": 412, "height": 900})
        page.wait_for_timeout(200)
        summary.click()
        page.wait_for_timeout(150)
        page.screenshot(path=os.path.join(HERE, "staging-open-412.png"))
        page.locator("h1").first.click()
        page.wait_for_timeout(200)
        proof["assertions"]["closes_on_outside_click_at_412"] = (
            page.evaluate("() => document.querySelector('.cal-add').open") is False
        )
        page.screenshot(path=os.path.join(HERE, "staging-closed-412.png"))

        context.close()
        browser.close()

    proof["assertions"]["all_pass"] = all(
        v for k, v in proof["assertions"].items() if isinstance(v, bool)
    )
    with open(os.path.join(HERE, "staging-proof.json"), "w", encoding="utf-8") as fh:
        json.dump(proof, fh, indent=2)
        fh.write("\n")
    print(json.dumps(proof, indent=2))
    raise SystemExit(0 if proof["assertions"]["all_pass"] else 1)


if __name__ == "__main__":
    main()
