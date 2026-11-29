"""Crops of the two copy-edited blocks (#16 example message, #12 story card).

Both edits are copy, and the gate reads them in their cards rather than in a
tall full-page shot. local rebuild = docs/act-now.html.
"""
import pathlib

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = ROOT / "tests" / "evidence" / "act-now-feedback-2026-11-29"
PAGE = (ROOT / "docs" / "act-now.html").as_uri()
WIDTHS = [412, 1440]
TARGETS = {
    "storycard": ".card--glow",
    "example": "blockquote",
}


def main() -> int:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width in WIDTHS:
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.goto(PAGE, wait_until="networkidle")
            for name, selector in TARGETS.items():
                path = OUT / f"after-{name}-{width}.png"
                page.locator(selector).first.screenshot(path=str(path))
                print(f"after {width} {name} -> {path.relative_to(ROOT)}")
            page.close()
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
