"""Full-page captures of the rebuilt act-now.html at the five gate widths.

The release gate reviews the changed page at 412/768/1024/1100/1440. These are
the local rebuild (docs/act-now.html), the same bytes the gate report hashes.
1243 is included as well: it is the filer's screenshot width for the #11
gutter judgment.
"""
import pathlib

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = ROOT / "tests" / "evidence" / "act-now-feedback-2026-11-29"
PAGE = (ROOT / "docs" / "act-now.html").as_uri()
WIDTHS = [412, 768, 1024, 1100, 1243, 1440]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width in WIDTHS:
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.goto(PAGE, wait_until="networkidle")
            path = OUT / f"after-act-now-{width}.png"
            page.screenshot(path=str(path), full_page=True)
            page.close()
            print(f"after {width} -> {path.relative_to(ROOT)}")
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
