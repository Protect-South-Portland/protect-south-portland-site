"""Element-level before/after captures for the act-now feedback leg (#16/#12/#11 + operator pill-centering).

after: the local rebuild in this worktree (file://)
before: production as it stands (pre-change)
Only the elements the reviews need are captured, so the reviewer reads small crops.
"""
import pathlib
import sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = ROOT / "tests" / "evidence" / "act-now-feedback-2026-11-29"
AFTER = (ROOT / "docs" / "act-now.html").as_uri()
BEFORE = "https://www.protectsouthportland.org/act-now.html"
WIDTHS = [412, 768, 1024, 1100, 1243, 1440]
TARGETS = {
    "asksteps": (".ask-steps", 0),
    "pills": (".ask-step__action", 0),
}

def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for label, url in (("before", BEFORE), ("after", AFTER)):
            for width in WIDTHS:
                page = browser.new_page(viewport={"width": width, "height": 900})
                page.goto(url, wait_until="networkidle")
                for name, (selector, nth) in TARGETS.items():
                    loc = page.locator(selector).nth(nth)
                    if loc.count() == 0:
                        print(f"{label} {width} {name}: selector absent", file=sys.stderr)
                        continue
                    path = OUT / f"{label}-{name}-{width}.png"
                    loc.screenshot(path=str(path))
                    print(f"{label} {width} {name} -> {path.relative_to(ROOT)}")
                page.close()
        browser.close()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
